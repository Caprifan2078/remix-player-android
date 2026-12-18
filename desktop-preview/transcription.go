package main

import (
	"context"
	"fmt"
	"math"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"
)

var whisperMu sync.Mutex

type whisperModelSpec struct {
	ID        string `json:"id"`
	Label     string `json:"label"`
	File      string `json:"-"`
	SizeMB    int    `json:"sizeMB"`
	Path      string `json:"-"`
	Installed bool   `json:"installed"`
}

type whisperLocation struct {
	Dir    string
	Binary string
	Models []whisperModelSpec
}

func whisperDirs(storeDir string) []string {
	dirs := []string{}
	add := func(p string) {
		if p == "" {
			return
		}
		for _, d := range dirs {
			if strings.EqualFold(d, p) {
				return
			}
		}
		dirs = append(dirs, p)
	}
	if v := strings.TrimSpace(os.Getenv("REMIX_WHISPER_DIR")); v != "" {
		add(v)
	}
	add(filepath.Join(storeDir, "models", "whisper"))
	if base, e := os.UserConfigDir(); e == nil {
		add(filepath.Join(base, "RemixPlayerImportPreview", "models", "whisper"))
	}
	return dirs
}

func findWhisper(storeDir string) whisperLocation {
	var loc whisperLocation
	candidates := []struct {
		id, label, file string
		size            int
	}{
		{"base", "Whisper base · точнее", "ggml-base.bin", 141},
		{"tiny", "Whisper tiny · быстрее", "ggml-tiny.bin", 74},
		{"small", "Whisper small · максимум", "ggml-small.bin", 466},
	}
	for _, dir := range whisperDirs(storeDir) {
		if loc.Binary == "" {
			for _, b := range []string{filepath.Join(dir, "Release", "whisper-cli.exe"), filepath.Join(dir, "whisper-cli.exe"), filepath.Join(dir, "Release", "main.exe"), filepath.Join(dir, "main.exe")} {
				if st, e := os.Stat(b); e == nil && !st.IsDir() {
					loc.Binary = b
					loc.Dir = dir
					break
				}
			}
		}
	}
	if loc.Dir == "" {
		return loc
	}
	loc.Models = []whisperModelSpec{}
	for _, c := range candidates {
		m := whisperModelSpec{ID: c.id, Label: c.label, File: c.file, SizeMB: c.size}
		for _, dir := range whisperDirs(storeDir) {
			p := filepath.Join(dir, c.file)
			if st, e := os.Stat(p); e == nil && !st.IsDir() {
				m.Path = p
				m.Installed = true
				break
			}
		}
		loc.Models = append(loc.Models, m)
	}
	return loc
}

func (a *app) whisperStatus(w http.ResponseWriter, r *http.Request) {
	loc := findWhisper(a.dir)
	models := make([]map[string]any, 0, len(loc.Models))
	def := ""
	for _, m := range loc.Models {
		models = append(models, map[string]any{"id": m.ID, "label": m.Label, "sizeMB": m.SizeMB, "installed": m.Installed})
		if m.Installed && def == "" {
			def = m.ID
		}
	}
	jsonReply(w, 200, map[string]any{"available": loc.Binary != "" && def != "", "binary": loc.Binary != "", "defaultModel": def, "models": models})
}

var srtTimeRe = regexp.MustCompile(`^(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->`)

func srtToLRC(srt string) (string, int) {
	lines := strings.Split(strings.ReplaceAll(srt, "\r\n", "\n"), "\n")
	out := []string{}
	prev := ""
	for i := 0; i < len(lines); i++ {
		m := srtTimeRe.FindStringSubmatch(strings.TrimSpace(lines[i]))
		if m == nil {
			continue
		}
		h, _ := strconv.Atoi(m[1])
		mi, _ := strconv.Atoi(m[2])
		se, _ := strconv.Atoi(m[3])
		frac := m[4]
		for len(frac) < 3 {
			frac += "0"
		}
		ms, _ := strconv.Atoi(frac[:3])
		sec := float64(h*3600+mi*60+se) + float64(ms)/1000
		i++
		parts := []string{}
		for ; i < len(lines); i++ {
			t := strings.TrimSpace(lines[i])
			if t == "" {
				break
			}
			if srtTimeRe.MatchString(t) {
				i--
				break
			}
			if _, e := strconv.Atoi(t); e == nil {
				continue
			}
			parts = append(parts, t)
		}
		text := strings.Join(strings.Fields(strings.Join(parts, " ")), " ")
		text = strings.TrimPrefix(text, "- ")
		if text == "" || !utf8.ValidString(text) {
			continue
		}
		if text == prev {
			continue
		}
		prev = text
		totalSec := int(math.Floor(sec))
		cs := int(math.Round((sec - float64(totalSec)) * 100))
		if cs >= 100 {
			totalSec++
			cs = 0
		}
		out = append(out, fmt.Sprintf("[%02d:%02d.%02d] %s", totalSec/60, totalSec%60, cs, text))
	}
	return strings.Join(out, "\n"), len(out)
}

func allowedWhisperExt(ext string) bool {
	switch ext {
	case "mp3", "wav", "flac", "ogg", "webm":
		return true
	}
	return false
}

func (a *app) transcribe(w http.ResponseWriter, r *http.Request, raw string) {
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
	t := s.Tracks[i]
	if !allowedWhisperExt(t.Ext) {
		apiError(w, 400, fmt.Errorf("Whisper не читает формат %s — распознавание доступно для mp3/wav/flac/ogg", t.Ext))
		return
	}
	loc := findWhisper(a.dir)
	if loc.Binary == "" {
		apiError(w, 503, fail("локальный Whisper не установлен (models/whisper)"))
		return
	}
	want := strings.TrimSpace(r.URL.Query().Get("model"))
	if want == "" {
		want = "base"
	}
	var model *whisperModelSpec
	for k := range loc.Models {
		if loc.Models[k].ID == want && loc.Models[k].Installed {
			model = &loc.Models[k]
			break
		}
	}
	if model == nil {
		for k := range loc.Models {
			if loc.Models[k].Installed {
				model = &loc.Models[k]
				break
			}
		}
	}
	if model == nil {
		apiError(w, 503, fail("модель Whisper не установлена"))
		return
	}
	lang := strings.TrimSpace(r.URL.Query().Get("lang"))
	if lang == "" {
		lang = "auto"
	}
	if lang != "auto" {
		for _, c := range lang {
			if c < 'a' || c > 'z' {
				apiError(w, 400, fail("invalid language"))
				return
			}
		}
		if len(lang) < 2 || len(lang) > 3 {
			apiError(w, 400, fail("invalid language"))
			return
		}
	}
	if !whisperMu.TryLock() {
		apiError(w, 409, fail("распознавание уже выполняется — дождитесь окончания"))
		return
	}
	defer whisperMu.Unlock()
	audioFile := audioPath(a.dir, t)
	if _, e = os.Stat(audioFile); e != nil {
		apiError(w, 404, fail("audio file not found"))
		return
	}
	tmp, e := os.MkdirTemp("", "remix-whisper-")
	if e != nil {
		apiError(w, 500, e)
		return
	}
	defer os.RemoveAll(tmp)
	prefix := filepath.Join(tmp, "out")
	threads := runtime.NumCPU()
	if threads < 2 {
		threads = 2
	}
	if threads > 4 {
		threads = 4
	}
	timeout := 6 * time.Minute
	ctx, cancel := context.WithTimeout(r.Context(), timeout)
	defer cancel()
	args := []string{"-m", model.Path, "-f", audioFile, "-l", lang, "-osrt", "-of", prefix, "-np", "-t", strconv.Itoa(threads), "-ml", "64", "-sow"}
	cmd := exec.CommandContext(ctx, loc.Binary, args...)
	cmd.Dir = filepath.Dir(loc.Binary)
	start := time.Now()
	out, runErr := cmd.CombinedOutput()
	if runErr != nil {
		msg := strings.TrimSpace(string(out))
		if len(msg) > 300 {
			msg = msg[len(msg)-300:]
		}
		if ctx.Err() != nil {
			apiError(w, 504, fail("распознавание превысило лимит времени"))
			return
		}
		apiError(w, 500, fmt.Errorf("Whisper завершился с ошибкой: %v (%s)", runErr, msg))
		return
	}
	srt, e := os.ReadFile(prefix + ".srt")
	if e != nil {
		apiError(w, 500, fail("Whisper не создал результат"))
		return
	}
	lrc, count := srtToLRC(string(srt))
	if count == 0 || strings.TrimSpace(lrc) == "" {
		apiError(w, 422, fail("речь не распознана — возможно, это инструментал или тишина"))
		return
	}
	lyricsMu.Lock()
	m, e := loadLyricsOverrides(a.dir)
	if e == nil {
		m[strconv.Itoa(i)] = lyricOverride{Lyrics: lrc, Source: "whisper"}
		e = saveLyricsOverrides(a.dir, m)
	}
	lyricsMu.Unlock()
	if e != nil {
		apiError(w, 500, e)
		return
	}
	jsonReply(w, 200, map[string]any{"ok": true, "lyrics": lrc, "segments": count, "model": model.ID, "elapsedMs": time.Since(start).Milliseconds()})
}
