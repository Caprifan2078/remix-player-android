package main

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"io"
	"mime"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

//go:embed ui/*
var assets embed.FS

type app struct {
	dir, token, host string
	mu               sync.Mutex
	busy             bool
	cancel           context.CancelFunc
	stage            string
	n, total         int64
	last             atomic.Int64
	shutdown         func()
}

func newApp(dir, token, host string) *app {
	a := &app{dir: dir, token: token, host: host}
	a.last.Store(time.Now().Unix())
	return a
}
func jsonReply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}
func apiError(w http.ResponseWriter, code int, e error) {
	jsonReply(w, code, map[string]string{"error": e.Error()})
}
func (a *app) progress(stage string, n, total int64) {
	a.mu.Lock()
	a.stage = stage
	a.n = n
	a.total = total
	a.mu.Unlock()
}
func (a *app) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Referrer-Policy", "no-referrer")
	w.Header().Set("X-Frame-Options", "DENY")
	w.Header().Set("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; media-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
	if r.Host != a.host {
		http.Error(w, "Forbidden host", 403)
		return
	}
	prefix := "/" + a.token + "/"
	if !strings.HasPrefix(r.URL.Path, prefix) {
		http.NotFound(w, r)
		return
	}
	p := strings.TrimPrefix(r.URL.Path, prefix)
	if r.Method == "POST" {
		if r.Header.Get("X-Remix-Request") != "1" || (r.Header.Get("Origin") != "" && r.Header.Get("Origin") != "http://"+a.host) {
			http.Error(w, "Forbidden request", 403)
			return
		}
	} else if r.Method != "GET" && r.Method != "HEAD" {
		http.Error(w, "Method not allowed", 405)
		return
	}
	a.last.Store(time.Now().Unix())
	switch {
	case (p == "" || p == "style.css" || p == "app.js" || p == "studio.js" || p == "cover.svg") && r.Method == "GET":
		if p == "" {
			p = "index.html"
		}
		b, e := assets.ReadFile("ui/" + p)
		if e != nil {
			http.NotFound(w, r)
			return
		}
		typ := map[string]string{"index.html": "text/html; charset=utf-8", "style.css": "text/css; charset=utf-8", "app.js": "text/javascript; charset=utf-8", "studio.js": "text/javascript; charset=utf-8", "cover.svg": "image/svg+xml"}[p]
		w.Header().Set("Content-Type", typ)
		w.Write(b)
	case p == "api/library" && r.Method == "GET":
		s, e := Load(a.dir)
		if e != nil {
			apiError(w, 500, e)
			return
		}
		meta, me := loadUserMeta(a.dir)
		type row struct {
			Title, Artist string
			Favorite      bool
			Root          int
		}
		ts := make([]row, 0, len(s.Tracks))
		for i, t := range s.Tracks {
			fav := t.Favorite
			if v, ok := meta.Favorites[strconv.Itoa(i)]; ok {
				fav = v
			}
			ts = append(ts, row{t.Title, t.Artist, fav, t.Root})
		}
		playlists := s.Playlists
		if me == nil {
			playlists = mergedPlaylists(s.Playlists, meta)
		}
		jsonReply(w, 200, map[string]any{"tracks": ts, "playlists": playlists, "preferred": s.Preferred})
	case strings.HasPrefix(p, "api/track/") && r.Method == "GET":
		s, e := Load(a.dir)
		if e != nil {
			apiError(w, 500, e)
			return
		}
		i, e := index(strings.TrimPrefix(p, "api/track/"), len(s.Tracks))
		if e != nil {
			http.NotFound(w, r)
			return
		}
		t := s.Tracks[i]
		lyric := t.Lyrics
		fallback := false
		source := ""
		translation := s.Translations[i]
		if ov, ok := lyricOverrideFor(a.dir, i); ok {
			lyric = ov.Lyrics
			source = ov.Source
			if len(ov.Translation) > 0 {
				translation = ov.Translation
			} else if strings.TrimSpace(lyric) != strings.TrimSpace(t.Lyrics) {
				// The saved text differs from the original: a translation of the old text is stale.
				translation = nil
			}
		} else if strings.TrimSpace(lyric) == "" && t.Root != i {
			lyric = s.Tracks[t.Root].Lyrics
			fallback = lyric != ""
		}
		jsonReply(w, 200, map[string]any{"lyrics": lyric, "translation": translation, "fallback": fallback, "source": source})
	case strings.HasPrefix(p, "api/audio/") && (r.Method == "GET" || r.Method == "HEAD"):
		s, e := Load(a.dir)
		if e != nil {
			apiError(w, 500, e)
			return
		}
		i, e := index(strings.TrimPrefix(p, "api/audio/"), len(s.Tracks))
		if e != nil {
			http.NotFound(w, r)
			return
		}
		t := s.Tracks[i]
		f, e := os.Open(audioPath(a.dir, t))
		if e != nil {
			http.NotFound(w, r)
			return
		}
		defer f.Close()
		st, e := f.Stat()
		if e != nil || !st.Mode().IsRegular() {
			http.NotFound(w, r)
			return
		}
		typ := map[string]string{"mp3": "audio/mpeg", "wav": "audio/wav", "m4a": "audio/mp4", "flac": "audio/flac", "ogg": "audio/ogg", "opus": "audio/ogg", "webm": "audio/webm", "aac": "audio/aac"}[t.Ext]
		if typ == "" {
			typ = mime.TypeByExtension("." + t.Ext)
		}
		if typ == "" {
			typ = "application/octet-stream"
		}
		w.Header().Set("Content-Type", typ)
		http.ServeContent(w, r, "track."+t.Ext, st.ModTime(), f)
	case strings.HasPrefix(p, "api/track/") && strings.HasSuffix(p, "/favorite") && r.Method == "POST":
		a.setFavorite(w, r, strings.TrimSuffix(strings.TrimPrefix(p, "api/track/"), "/favorite"))
	case p == "api/playlists" && r.Method == "POST":
		a.playlists(w, r)
	case strings.HasPrefix(p, "api/track/") && strings.HasSuffix(p, "/translate") && r.Method == "POST":
		a.translateTrack(w, r, strings.TrimSuffix(strings.TrimPrefix(p, "api/track/"), "/translate"))
	case strings.HasPrefix(p, "api/track/") && strings.HasSuffix(p, "/lyrics") && (r.Method == "POST" || r.Method == "DELETE"):
		a.trackLyrics(w, r, strings.TrimSuffix(strings.TrimPrefix(p, "api/track/"), "/lyrics"))
	case p == "api/lyrics/search" && r.Method == "POST":
		a.lyricSearch(w, r)
	case p == "api/catalog/search" && r.Method == "POST":
		a.catalogSearch(w, r)
	case p == "api/catalog/add" && r.Method == "POST":
		a.catalogAdd(w, r)
	case p == "api/whisper/status" && r.Method == "GET":
		a.whisperStatus(w, r)
	case p == "api/export/status" && r.Method == "GET":
		a.exportStatus(w, r)
	case p == "api/export/convert" && r.Method == "POST":
		a.exportConvert(w, r)
	case strings.HasPrefix(p, "api/stems/") && (r.Method == "GET" || r.Method == "POST"):
		a.stemsRoute(w, r, strings.TrimPrefix(p, "api/stems/"))
	case strings.HasPrefix(p, "api/transcribe/") && r.Method == "POST":
		a.transcribe(w, r, strings.TrimPrefix(p, "api/transcribe/"))
	case p == "api/status" && r.Method == "GET":
		a.mu.Lock()
		v := map[string]any{"busy": a.busy, "stage": a.stage, "n": a.n, "total": a.total}
		a.mu.Unlock()
		jsonReply(w, 200, v)
	case p == "api/cancel" && r.Method == "POST":
		a.mu.Lock()
		if a.cancel != nil {
			a.cancel()
		}
		a.mu.Unlock()
		jsonReply(w, 200, map[string]bool{"ok": true})
	case p == "api/import" && r.Method == "POST":
		a.importArchive(w, r)
	case p == "api/exit" && r.Method == "POST":
		a.mu.Lock()
		busy := a.busy
		a.mu.Unlock()
		if busy {
			apiError(w, 409, fmt.Errorf("Импорт ещё выполняется"))
			return
		}
		jsonReply(w, 200, map[string]bool{"ok": true})
		if a.shutdown != nil {
			go a.shutdown()
		}
	default:
		http.NotFound(w, r)
	}
}
func (a *app) importArchive(w http.ResponseWriter, r *http.Request) {
	a.mu.Lock()
	if a.busy {
		a.mu.Unlock()
		apiError(w, 409, fmt.Errorf("Импорт уже выполняется"))
		return
	}
	ctx, cancel := context.WithCancel(r.Context())
	a.busy = true
	a.cancel = cancel
	a.stage = "Копирование ZIP"
	a.n = 0
	a.total = r.ContentLength
	a.mu.Unlock()
	defer func() { cancel(); a.mu.Lock(); a.busy = false; a.cancel = nil; a.mu.Unlock() }()
	if r.ContentLength > maxTotal+maxMeta+1<<30 {
		apiError(w, 413, fmt.Errorf("Архив превышает лимит"))
		return
	}
	if e := os.MkdirAll(a.dir, 0700); e != nil {
		apiError(w, 500, e)
		return
	}
	f, e := os.CreateTemp(a.dir, "upload-*.zip")
	if e != nil {
		apiError(w, 500, e)
		return
	}
	defer os.Remove(f.Name())
	defer f.Close()
	body := http.MaxBytesReader(w, r.Body, maxTotal+maxMeta+(1<<30))
	defer body.Close()
	buf := make([]byte, 256<<10)
	var n int64
	for {
		if e = ctx.Err(); e != nil {
			apiError(w, 409, e)
			return
		}
		k, er := body.Read(buf)
		if k > 0 {
			written, ew := f.Write(buf[:k])
			n += int64(written)
			if ew != nil {
				apiError(w, 500, ew)
				return
			}
			a.progress("Копирование ZIP", n, r.ContentLength)
		}
		if er == io.EOF {
			break
		}
		if er != nil {
			apiError(w, 400, er)
			return
		}
	}
	if e = f.Close(); e != nil {
		apiError(w, 500, e)
		return
	}
	a.progress("Проверка аудиофайлов", 0, 0)
	out, e := Import(ctx, a.dir, f.Name(), func(n, total int) { a.progress("Проверка аудиофайлов", int64(n), int64(total)) })
	if e != nil {
		apiError(w, 400, e)
		return
	}
	a.progress("Готово", 1, 1)
	jsonReply(w, 200, out)
}
func parsePort(addr string) int {
	i := strings.LastIndex(addr, ":")
	n, _ := strconv.Atoi(addr[i+1:])
	return n
}
