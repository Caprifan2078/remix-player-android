package main

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"html"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"time"
)

const maxCatalogFile = 250 << 20

type commonsResult struct {
	Title    string `json:"title"`
	Artist   string `json:"artist"`
	License  string `json:"license"`
	Duration string `json:"duration,omitempty"`
	SizeMB   int    `json:"sizeMB"`
	Ext      string `json:"ext"`
	URL      string `json:"url"`
}

type commonsResponse struct {
	Query struct {
		Pages map[string]struct {
			Title     string `json:"title"`
			ImageInfo []struct {
				URL     string `json:"url"`
				Size    int64  `json:"size"`
				Mime    string `json:"mime"`
				ExtMeta map[string]struct {
					Value string `json:"value"`
				} `json:"extmetadata"`
			} `json:"imageinfo"`
		} `json:"pages"`
	} `json:"query"`
}

var htmlTagRe = regexp.MustCompile(`<[^>]*>`)

func stripHTML(s string) string {
	s = htmlTagRe.ReplaceAllString(s, " ")
	s = html.UnescapeString(s)
	s = strings.Join(strings.Fields(s), " ")
	if len(s) > 300 {
		s = s[:300]
	}
	return s
}

func commonsExtFromMime(mime string) string {
	switch strings.ToLower(strings.TrimSpace(mime)) {
	case "audio/ogg", "application/ogg":
		return "ogg"
	case "audio/mpeg":
		return "mp3"
	case "audio/flac", "audio/x-flac":
		return "flac"
	case "audio/wav", "audio/x-wav":
		return "wav"
	case "audio/webm":
		return "webm"
	case "audio/opus":
		return "opus"
	}
	return ""
}

func parseCommonsResponse(data []byte) ([]commonsResult, error) {
	var resp commonsResponse
	if e := json.Unmarshal(data, &resp); e != nil {
		return nil, fail("invalid Commons response")
	}
	out := []commonsResult{}
	for _, page := range resp.Query.Pages {
		if len(page.ImageInfo) == 0 {
			continue
		}
		ii := page.ImageInfo[0]
		ext := commonsExtFromMime(ii.Mime)
		if ext == "" || ii.Size <= 0 || ii.Size > maxCatalogFile {
			continue
		}
		u, e := url.Parse(ii.URL)
		if e != nil || u.Scheme != "https" || !strings.EqualFold(u.Host, "upload.wikimedia.org") {
			continue
		}
		title := strings.TrimPrefix(page.Title, "File:")
		title = strings.TrimSuffix(title, filepath.Ext(title))
		title = strings.ReplaceAll(title, "_", " ")
		artist := stripHTML(ii.ExtMeta["Artist"].Value)
		license := stripHTML(ii.ExtMeta["LicenseShortName"].Value)
		dur := stripHTML(ii.ExtMeta["Duration"].Value)
		out = append(out, commonsResult{
			Title: title, Artist: artist, License: license, Duration: dur,
			SizeMB: int((ii.Size + (1 << 20) - 1) >> 20), Ext: ext, URL: ii.URL,
		})
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].SizeMB < out[j].SizeMB })
	if len(out) > 12 {
		out = out[:12]
	}
	return out, nil
}

func (a *app) catalogSearch(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Query string `json:"query"`
	}
	body := http.MaxBytesReader(w, r.Body, 16<<10)
	defer body.Close()
	b, e := io.ReadAll(body)
	if e != nil {
		apiError(w, 400, e)
		return
	}
	if e = json.Unmarshal(b, &req); e != nil || strings.TrimSpace(req.Query) == "" {
		apiError(w, 400, fail("введите поисковый запрос"))
		return
	}
	q := url.Values{}
	q.Set("action", "query")
	q.Set("format", "json")
	q.Set("generator", "search")
	q.Set("gsrnamespace", "6")
	q.Set("gsrsearch", strings.TrimSpace(req.Query)+" filetype:audio")
	q.Set("gsrlimit", "20")
	q.Set("prop", "imageinfo")
	q.Set("iiprop", "url|size|mime|extmetadata")
	q.Set("iiextmetadatafilter", "Artist|LicenseShortName|Duration")
	ctx, cancel := context.WithTimeout(r.Context(), 15*time.Second)
	defer cancel()
	hr, e := http.NewRequestWithContext(ctx, "GET", "https://commons.wikimedia.org/w/api.php?"+q.Encode(), nil)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	hr.Header.Set("User-Agent", "RemixPlayerDesktopPreview/1.0 (local music player; Wikimedia Commons catalog)")
	hr.Header.Set("Accept", "application/json")
	resp, e := (&http.Client{Timeout: 15 * time.Second}).Do(hr)
	if e != nil {
		apiError(w, 502, fmt.Errorf("каталог недоступен: %v", e))
		return
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		apiError(w, 502, fmt.Errorf("Wikimedia Commons HTTP %d", resp.StatusCode))
		return
	}
	data, e := io.ReadAll(io.LimitReader(resp.Body, 4<<20))
	if e != nil {
		apiError(w, 502, e)
		return
	}
	results, e := parseCommonsResponse(data)
	if e != nil {
		apiError(w, 502, e)
		return
	}
	jsonReply(w, 200, map[string]any{"results": results, "query": req.Query})
}

var catalogExtAllowed = map[string]bool{"mp3": true, "ogg": true, "opus": true, "flac": true, "wav": true, "webm": true}

func allowedCommonsHost(u *url.URL) bool {
	return u != nil && u.Scheme == "https" && u.User == nil && strings.EqualFold(u.Host, "upload.wikimedia.org")
}

func addCatalogFile(storeDir, srcPath, ext, title, artist string) (idx int, hash string, existing bool, e error) {
	ext = strings.ToLower(ext)
	title = strings.TrimSpace(title)
	artist = strings.TrimSpace(artist)
	if title == "" {
		title = "Без названия"
	}
	if artist == "" {
		artist = "Неизвестный исполнитель"
	}
	if len(title) > 16384 || len(artist) > 16384 {
		return 0, "", false, fail("слишком длинное название или исполнитель")
	}
	if !catalogExtAllowed[ext] {
		return 0, "", false, fail("неподдерживаемый аудиоформат")
	}
	f, e := os.Open(srcPath)
	if e != nil {
		return 0, "", false, e
	}
	h := sha256.New()
	n, e := io.Copy(h, f)
	f.Close()
	if e != nil {
		return 0, "", false, e
	}
	if n <= 0 || n > maxCatalogFile {
		return 0, "", false, fail("недопустимый размер файла")
	}
	hash = hex.EncodeToString(h.Sum(nil))
	if e = os.MkdirAll(storeDir, 0700); e != nil {
		return 0, "", false, e
	}
	unlock, e := lockStore(storeDir)
	if e != nil {
		return 0, "", false, e
	}
	defer unlock()
	s, e := Load(storeDir)
	if e != nil {
		return 0, "", false, e
	}
	for j, t := range s.Tracks {
		if t.Root == j && t.Hash == hash && t.Ext == ext {
			return j, hash, true, nil
		}
	}
	if len(s.Tracks) >= maxTracks {
		return 0, "", false, fail("достигнут лимит треков")
	}
	if e = os.MkdirAll(filepath.Join(storeDir, "audio"), 0700); e != nil {
		return 0, "", false, e
	}
	dest := filepath.Join(storeDir, "audio", hash+"."+ext)
	if _, statErr := os.Stat(dest); statErr == nil {
		if verr := verifyBlob(context.Background(), dest, hash); verr != nil {
			if e = copyFileAtomic(srcPath, dest); e != nil {
				return 0, "", false, e
			}
		}
	} else if os.IsNotExist(statErr) {
		if e = copyFileAtomic(srcPath, dest); e != nil {
			return 0, "", false, e
		}
	} else {
		return 0, "", false, statErr
	}
	j := len(s.Tracks)
	s.Tracks = append(s.Tracks, Track{Title: title, Artist: artist, Root: j, Hash: hash, Ext: ext})
	s.Generation++
	if e = writeState(storeDir, s); e != nil {
		return 0, "", false, e
	}
	return j, hash, false, nil
}

func (a *app) catalogAdd(w http.ResponseWriter, r *http.Request) {
	var req struct {
		URL    string `json:"url"`
		Title  string `json:"title"`
		Artist string `json:"artist"`
		Ext    string `json:"ext"`
	}
	body := http.MaxBytesReader(w, r.Body, 64<<10)
	defer body.Close()
	b, e := io.ReadAll(body)
	if e != nil {
		apiError(w, 400, e)
		return
	}
	if e = json.Unmarshal(b, &req); e != nil {
		apiError(w, 400, fail("invalid catalog request"))
		return
	}
	u, e := url.Parse(strings.TrimSpace(req.URL))
	if e != nil || !allowedCommonsHost(u) {
		apiError(w, 400, fail("разрешены только файлы upload.wikimedia.org"))
		return
	}
	ext := strings.ToLower(strings.TrimSpace(req.Ext))
	if !catalogExtAllowed[ext] {
		ext = strings.TrimPrefix(strings.ToLower(filepath.Ext(u.Path)), ".")
	}
	if !catalogExtAllowed[ext] {
		apiError(w, 400, fail("неподдерживаемый аудиоформат"))
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Minute)
	defer cancel()
	hr, e := http.NewRequestWithContext(ctx, "GET", u.String(), nil)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	hr.Header.Set("User-Agent", "RemixPlayerDesktopPreview/1.0 (local music player; Wikimedia Commons catalog)")
	client := &http.Client{
		Timeout: 2 * time.Minute,
		CheckRedirect: func(req *http.Request, via []*http.Request) error {
			if len(via) > 5 {
				return fail("слишком много перенаправлений")
			}
			if !allowedCommonsHost(req.URL) {
				return fail("недопустимое перенаправление")
			}
			return nil
		},
	}
	resp, e := client.Do(hr)
	if e != nil {
		apiError(w, 502, fmt.Errorf("скачивание недоступно: %v", e))
		return
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		apiError(w, 502, fmt.Errorf("Wikimedia HTTP %d", resp.StatusCode))
		return
	}
	if ct := commonsExtFromMime(resp.Header.Get("Content-Type")); ct != "" && req.Ext == "" {
		ext = ct
	}
	if !catalogExtAllowed[ext] {
		apiError(w, 400, fail("неподдерживаемый аудиоформат"))
		return
	}
	tmp, e := os.CreateTemp("", "remix-catalog-*."+ext)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	tmpName := tmp.Name()
	defer os.Remove(tmpName)
	n, e := io.Copy(tmp, io.LimitReader(resp.Body, maxCatalogFile+1))
	if ce := tmp.Close(); e == nil {
		e = ce
	}
	if e != nil {
		apiError(w, 502, e)
		return
	}
	if n <= 0 || n > maxCatalogFile {
		apiError(w, 413, fail("файл слишком большой или пустой"))
		return
	}
	idx, hash, existing, e := addCatalogFile(a.dir, tmpName, ext, req.Title, req.Artist)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	title, artist := req.Title, req.Artist
	if s, er := Load(a.dir); er == nil && idx < len(s.Tracks) {
		title, artist = s.Tracks[idx].Title, s.Tracks[idx].Artist
	}
	jsonReply(w, 200, map[string]any{"ok": true, "index": idx, "existing": existing, "title": title, "artist": artist, "ext": ext, "sizeBytes": n, "hash": hash})
}
