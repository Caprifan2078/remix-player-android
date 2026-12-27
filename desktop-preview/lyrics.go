package main

import (
	"context"
	"encoding/json"
	"fmt"
	"html"
	"io"
	"math"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode"
	"unicode/utf8"
)

const maxLyrics = 2 << 20

type lyricOverride struct {
	Lyrics      string   `json:"lyrics"`
	Source      string   `json:"source,omitempty"`
	Translation []string `json:"translation,omitempty"`
}

type lyricResult struct {
	ID           int     `json:"id"`
	Title        string  `json:"title"`
	Artist       string  `json:"artist"`
	Duration     float64 `json:"duration"`
	SyncedLyrics string  `json:"syncedLyrics,omitempty"`
	PlainLyrics  string  `json:"plainLyrics,omitempty"`
}

type lyricSearchResponse struct {
	Best    *lyricResult  `json:"best"`
	Results []lyricResult `json:"results"`
}

type lrcCandidate struct {
	ID           int     `json:"id"`
	TrackName    string  `json:"trackName"`
	ArtistName   string  `json:"artistName"`
	Duration     float64 `json:"duration"`
	SyncedLyrics string  `json:"syncedLyrics"`
	PlainLyrics  string  `json:"plainLyrics"`
	Instrumental bool    `json:"instrumental"`
}

var lyricsMu sync.Mutex

func lyricsFile(dir string) string { return filepath.Join(dir, "user-lyrics.json") }

func loadLyricsOverrides(dir string) (map[string]lyricOverride, error) {
	m := map[string]lyricOverride{}
	b, e := os.ReadFile(lyricsFile(dir))
	if os.IsNotExist(e) {
		return m, nil
	}
	if e != nil {
		return m, e
	}
	if len(b) == 0 {
		return m, nil
	}
	if e = json.Unmarshal(b, &m); e != nil {
		return map[string]lyricOverride{}, fail("invalid local lyrics")
	}
	if m == nil {
		m = map[string]lyricOverride{}
	}
	return m, nil
}

func saveLyricsOverrides(dir string, m map[string]lyricOverride) error {
	if e := os.MkdirAll(dir, 0700); e != nil {
		return e
	}
	b, e := json.Marshal(m)
	if e != nil {
		return e
	}
	f, e := os.CreateTemp(dir, "pending-lyrics-")
	if e != nil {
		return e
	}
	name := f.Name()
	defer os.Remove(name)
	if _, e = f.Write(b); e != nil {
		f.Close()
		return e
	}
	if e = f.Sync(); e != nil {
		f.Close()
		return e
	}
	if e = f.Close(); e != nil {
		return e
	}
	return os.Rename(name, lyricsFile(dir))
}

func lyricOverrideFor(dir string, i int) (lyricOverride, bool) {
	m, e := loadLyricsOverrides(dir)
	if e != nil {
		return lyricOverride{}, false
	}
	v, ok := m[strconv.Itoa(i)]
	return v, ok && strings.TrimSpace(v.Lyrics) != ""
}

func (a *app) trackLyrics(w http.ResponseWriter, r *http.Request, raw string) {
	s, e := Load(a.dir)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	i, e := index(raw, len(s.Tracks))
	if e != nil {
		apiError(w, 404, fail("track not found"))
		return
	}
	key := strconv.Itoa(i)
	if r.Method == "DELETE" {
		lyricsMu.Lock()
		defer lyricsMu.Unlock()
		m, e := loadLyricsOverrides(a.dir)
		if e != nil {
			apiError(w, 500, e)
			return
		}
		delete(m, key)
		if e = saveLyricsOverrides(a.dir, m); e != nil {
			apiError(w, 500, e)
			return
		}
		jsonReply(w, 200, map[string]any{"ok": true, "saved": false})
		return
	}
	var req struct {
		Lyrics string `json:"lyrics"`
		Source string `json:"source"`
	}
	body := http.MaxBytesReader(w, r.Body, maxLyrics+4096)
	defer body.Close()
	b, e := io.ReadAll(body)
	if e != nil {
		apiError(w, 400, e)
		return
	}
	if e = json.Unmarshal(b, &req); e != nil {
		apiError(w, 400, fail("invalid lyrics request"))
		return
	}
	if !utf8.ValidString(req.Lyrics) {
		apiError(w, 400, fail("invalid lyrics encoding"))
		return
	}
	lyric := strings.TrimSpace(req.Lyrics)
	if len(lyric) > maxLyrics {
		apiError(w, 413, fail("lyrics too large"))
		return
	}
	src := strings.TrimSpace(req.Source)
	if src != "lrclib" && src != "manual" && src != "whisper" {
		src = "manual"
	}
	lyricsMu.Lock()
	defer lyricsMu.Unlock()
	m, e := loadLyricsOverrides(a.dir)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	if lyric == "" {
		delete(m, key)
	} else {
		prev := m[key]
		ov := lyricOverride{Lyrics: lyric, Source: src}
		if strings.TrimSpace(prev.Lyrics) == lyric {
			// Saving the same text again (e.g. a source change) must not discard its translation.
			ov.Translation = prev.Translation
		}
		m[key] = ov
	}
	if e = saveLyricsOverrides(a.dir, m); e != nil {
		apiError(w, 500, e)
		return
	}
	jsonReply(w, 200, map[string]any{"ok": true, "saved": lyric != ""})
}

func scoreLyricCandidate(c lrcCandidate, title, artist string, dur float64) float64 {
	sc := 0.0
	if strings.TrimSpace(c.SyncedLyrics) != "" {
		sc += 60
	} else if strings.TrimSpace(c.PlainLyrics) != "" {
		sc += 20
	}
	if dur > 0 && c.Duration > 0 {
		d := math.Abs(c.Duration - dur)
		switch {
		case d <= 2:
			sc += 30
		case d <= 6:
			sc += 15
		case d > 20:
			sc -= 20
		}
	}
	if strings.EqualFold(strings.TrimSpace(c.TrackName), strings.TrimSpace(title)) {
		sc += 15
	}
	if artist != "" && strings.EqualFold(strings.TrimSpace(c.ArtistName), strings.TrimSpace(artist)) {
		sc += 10
	}
	if c.Instrumental {
		sc -= 100
	}
	return sc
}

func rankLyricCandidates(arr []lrcCandidate, title, artist string, dur float64, limit int) []lyricResult {
	type scored struct {
		c  lrcCandidate
		sc float64
	}
	rows := make([]scored, 0, len(arr))
	for _, c := range arr {
		if c.Instrumental {
			continue
		}
		syn := strings.TrimSpace(c.SyncedLyrics)
		plain := strings.TrimSpace(c.PlainLyrics)
		if syn == "" && plain == "" {
			continue
		}
		rows = append(rows, scored{c: c, sc: scoreLyricCandidate(c, title, artist, dur)})
	}
	sort.SliceStable(rows, func(i, j int) bool { return rows[i].sc > rows[j].sc })
	if limit > 0 && len(rows) > limit {
		rows = rows[:limit]
	}
	out := make([]lyricResult, 0, len(rows))
	for _, row := range rows {
		out = append(out, lyricResult{
			ID:           row.c.ID,
			Title:        row.c.TrackName,
			Artist:       row.c.ArtistName,
			Duration:     row.c.Duration,
			SyncedLyrics: strings.TrimSpace(row.c.SyncedLyrics),
			PlainLyrics:  strings.TrimSpace(row.c.PlainLyrics),
		})
	}
	return out
}

func searchLyrics(ctx context.Context, client *http.Client, title, artist string, dur float64) (lyricSearchResponse, error) {
	var out lyricSearchResponse
	out.Results = []lyricResult{}
	q := url.Values{}
	q.Set("track_name", title)
	if artist != "" {
		q.Set("artist_name", artist)
	}
	u := "https://lrclib.net/api/search?" + q.Encode()
	req, e := http.NewRequestWithContext(ctx, "GET", u, nil)
	if e != nil {
		return out, e
	}
	req.Header.Set("User-Agent", "RemixPlayerDesktopPreview/1.0 (local offline-first music player)")
	req.Header.Set("Accept", "application/json")
	resp, e := client.Do(req)
	if e != nil {
		return out, e
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return out, fmt.Errorf("LRCLIB HTTP %d", resp.StatusCode)
	}
	b, e := io.ReadAll(io.LimitReader(resp.Body, 4<<20))
	if e != nil {
		return out, e
	}
	var arr []lrcCandidate
	if e = json.Unmarshal(b, &arr); e != nil {
		return out, fail("invalid LRCLIB response")
	}
	out.Results = rankLyricCandidates(arr, title, artist, dur, 5)
	if len(out.Results) > 0 {
		best := out.Results[0]
		out.Best = &best
	}
	return out, nil
}

var lrcPrefixRe = regexp.MustCompile(`^\s*(?:\[\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?\]\s*)+`)
var wordTimeRe = regexp.MustCompile(`<\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?>`)

func lyricLinesForTranslation(raw string) []string {
	out := []string{}
	for _, line := range strings.Split(strings.ReplaceAll(raw, "\r\n", "\n"), "\n") {
		t := strings.TrimSpace(wordTimeRe.ReplaceAllString(lrcPrefixRe.ReplaceAllString(line, ""), ""))
		if t == "" || strings.HasPrefix(t, "[") {
			continue
		}
		out = append(out, t)
	}
	return out
}

func detectTextLang(s string) string {
	for _, r := range s {
		if unicode.Is(unicode.Cyrillic, r) {
			return "ru"
		}
	}
	return "en"
}

func cleanLang(s string) string {
	s = strings.ToLower(strings.TrimSpace(s))
	if len(s) < 2 || len(s) > 3 {
		return ""
	}
	for _, r := range s {
		if r < 'a' || r > 'z' {
			return ""
		}
	}
	return s
}

func translateLine(ctx context.Context, client *http.Client, text, from, to string) (string, error) {
	q := url.Values{}
	q.Set("q", text)
	q.Set("langpair", from+"|"+to)
	req, e := http.NewRequestWithContext(ctx, "GET", "https://api.mymemory.translated.net/get?"+q.Encode(), nil)
	if e != nil {
		return "", e
	}
	req.Header.Set("User-Agent", "RemixPlayerDesktopPreview/1.0 (local music player)")
	req.Header.Set("Accept", "application/json")
	resp, e := client.Do(req)
	if e != nil {
		return "", e
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return "", fmt.Errorf("MyMemory HTTP %d", resp.StatusCode)
	}
	b, e := io.ReadAll(io.LimitReader(resp.Body, 1<<20))
	if e != nil {
		return "", e
	}
	var out struct {
		ResponseStatus any `json:"responseStatus"`
		ResponseData   struct {
			TranslatedText string `json:"translatedText"`
		} `json:"responseData"`
	}
	if e = json.Unmarshal(b, &out); e != nil {
		return "", fail("invalid translator response")
	}
	if st := fmt.Sprint(out.ResponseStatus); st != "200" {
		return "", fmt.Errorf("переводчик вернул статус %s", st)
	}
	t := strings.TrimSpace(html.UnescapeString(out.ResponseData.TranslatedText))
	if t == "" {
		return "", fail("пустой перевод")
	}
	return t, nil
}

func (a *app) translateTrack(w http.ResponseWriter, r *http.Request, raw string) {
	s, e := Load(a.dir)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	i, e := index(raw, len(s.Tracks))
	if e != nil {
		apiError(w, 404, fail("track not found"))
		return
	}
	var req struct {
		From   string `json:"from"`
		Target string `json:"target"`
	}
	body := http.MaxBytesReader(w, r.Body, 4096)
	defer body.Close()
	if b, er := io.ReadAll(body); er == nil && len(strings.TrimSpace(string(b))) > 0 {
		_ = json.Unmarshal(b, &req)
	}
	lyric := s.Tracks[i].Lyrics
	source := ""
	if ov, ok := lyricOverrideFor(a.dir, i); ok {
		lyric = ov.Lyrics
		source = ov.Source
	} else if strings.TrimSpace(lyric) == "" && s.Tracks[i].Root != i {
		lyric = s.Tracks[s.Tracks[i].Root].Lyrics
	}
	if strings.TrimSpace(lyric) == "" {
		apiError(w, 400, fail("сначала добавьте, найдите или распознайте текст"))
		return
	}
	lines := lyricLinesForTranslation(lyric)
	if len(lines) == 0 {
		apiError(w, 400, fail("в тексте нет строк для перевода"))
		return
	}
	if len(lines) > 80 {
		lines = lines[:80]
	}
	from := cleanLang(req.From)
	if from == "" {
		from = detectTextLang(strings.Join(lines, " "))
	}
	to := cleanLang(req.Target)
	if to == "" {
		if from == "ru" {
			to = "en"
		} else {
			to = "ru"
		}
	}
	if to == from {
		if to == "ru" {
			to = "en"
		} else {
			to = "ru"
		}
	}
	ctx, cancel := context.WithTimeout(r.Context(), 120*time.Second)
	defer cancel()
	client := &http.Client{Timeout: 10 * time.Second}
	translated := make([]string, 0, len(lines))
	for _, ln := range lines {
		t, er := translateLine(ctx, client, ln, from, to)
		if er != nil {
			apiError(w, 502, fmt.Errorf("перевод недоступен: %v", er))
			return
		}
		translated = append(translated, t)
	}
	lyricsMu.Lock()
	m, e2 := loadLyricsOverrides(a.dir)
	if e2 == nil {
		key := strconv.Itoa(i)
		ov := m[key]
		if strings.TrimSpace(ov.Lyrics) == "" {
			ov.Lyrics = lyric
			ov.Source = source
			if ov.Source == "" {
				ov.Source = "manual"
			}
		} else if strings.TrimSpace(ov.Lyrics) != strings.TrimSpace(lyric) {
			// Lyrics were edited while the translation request was running: do not attach
			// a translation of the old text to the new one.
			lyricsMu.Unlock()
			apiError(w, 409, fail("текст песни изменился во время перевода — запустите перевод заново"))
			return
		}
		ov.Translation = translated
		m[key] = ov
		e2 = saveLyricsOverrides(a.dir, m)
	}
	lyricsMu.Unlock()
	if e2 != nil {
		apiError(w, 500, e2)
		return
	}
	jsonReply(w, 200, map[string]any{"ok": true, "from": from, "target": to, "lines": len(translated), "translation": translated})
}

func (a *app) lyricSearch(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Title    string  `json:"title"`
		Artist   string  `json:"artist"`
		Duration float64 `json:"duration"`
	}
	body := http.MaxBytesReader(w, r.Body, 32<<10)
	defer body.Close()
	b, e := io.ReadAll(body)
	if e != nil {
		apiError(w, 400, e)
		return
	}
	if e = json.Unmarshal(b, &req); e != nil {
		apiError(w, 400, fail("invalid search request"))
		return
	}
	req.Title = strings.TrimSpace(req.Title)
	req.Artist = strings.TrimSpace(req.Artist)
	if req.Title == "" {
		apiError(w, 400, fail("track title required"))
		return
	}
	if req.Artist == "Неизвестный исполнитель" {
		req.Artist = ""
	}
	ctx, cancel := context.WithTimeout(r.Context(), 8*time.Second)
	defer cancel()
	res, e := searchLyrics(ctx, &http.Client{Timeout: 8 * time.Second}, req.Title, req.Artist, req.Duration)
	if e != nil {
		apiError(w, 502, fmt.Errorf("онлайн-поиск недоступен: %v", e))
		return
	}
	jsonReply(w, 200, res)
}
