package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"
)

const maxLyrics = 2 << 20

type lyricOverride struct {
	Lyrics string `json:"lyrics"`
	Source string `json:"source,omitempty"`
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
		m[key] = lyricOverride{Lyrics: lyric, Source: src}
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
