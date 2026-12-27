package main

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"
)

var stemsMu sync.Mutex

var stemIDs = []string{"vocals", "drums", "bass", "other"}
var stemLabels = map[string]string{"vocals": "Вокал", "drums": "Барабаны", "bass": "Бас", "other": "Другое"}

type stemLocation struct {
	Script string
	Model  string
	Python string
	OK     bool
}

func findStems(storeDir string) stemLocation {
	var loc stemLocation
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
	add(strings.TrimSpace(os.Getenv("REMIX_STEMS_DIR")))
	add(filepath.Join(storeDir, "models", "stems"))
	if base, e := os.UserConfigDir(); e == nil {
		add(filepath.Join(base, "RemixPlayerImportPreview", "models", "stems"))
	}
	for _, d := range dirs {
		if loc.Script == "" {
			p := filepath.Join(d, "stems.py")
			if st, e := os.Stat(p); e == nil && !st.IsDir() {
				loc.Script = p
			}
		}
		if loc.Model == "" {
			p := filepath.Join(d, "htdemucs_fp16weights.onnx")
			if st, e := os.Stat(p); e == nil && !st.IsDir() {
				loc.Model = p
			}
		}
	}
	if v := strings.TrimSpace(os.Getenv("REMIX_PYTHON")); v != "" {
		loc.Python = v
	}
	if loc.Python == "" {
		if la := os.Getenv("LOCALAPPDATA"); la != "" {
			p := filepath.Join(la, "Programs", "Python", "Python312", "python.exe")
			if st, e := os.Stat(p); e == nil && !st.IsDir() {
				loc.Python = p
			}
		}
	}
	if loc.Python == "" {
		for _, name := range []string{"python.exe", "python"} {
			if p, e := exec.LookPath(name); e == nil {
				loc.Python = p
				break
			}
		}
	}
	loc.OK = loc.Script != "" && loc.Model != "" && loc.Python != "" && findFFmpeg(storeDir) != ""
	return loc
}

func stemsCacheDir(storeDir string, id int) string {
	return filepath.Join(storeDir, "stems", strconv.Itoa(id))
}

func stemsReady(storeDir string, id int) bool {
	dir := stemsCacheDir(storeDir, id)
	for _, sid := range stemIDs {
		st, e := os.Stat(filepath.Join(dir, sid+".mp3"))
		if e != nil || st.IsDir() || st.Size() == 0 {
			return false
		}
	}
	return true
}

func stemsPayload(id int) []map[string]string {
	out := make([]map[string]string, 0, len(stemIDs))
	for _, sid := range stemIDs {
		out = append(out, map[string]string{"id": sid, "label": stemLabels[sid], "url": "api/stems/" + strconv.Itoa(id) + "/" + sid})
	}
	return out
}

func (a *app) stemsRoute(w http.ResponseWriter, r *http.Request, rest string) {
	parts := strings.Split(strings.Trim(rest, "/"), "/")
	s, e := Load(a.dir)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	if len(parts) == 2 && r.Method == "GET" {
		id, e := index(parts[0], len(s.Tracks))
		if e != nil {
			http.NotFound(w, r)
			return
		}
		stem := parts[1]
		if _, ok := stemLabels[stem]; !ok {
			http.NotFound(w, r)
			return
		}
		f, e := os.Open(filepath.Join(stemsCacheDir(a.dir, id), stem+".mp3"))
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
		w.Header().Set("Content-Type", "audio/mpeg")
		http.ServeContent(w, r, stem+".mp3", st.ModTime(), f)
		return
	}
	if len(parts) != 1 {
		http.NotFound(w, r)
		return
	}
	id, e := index(parts[0], len(s.Tracks))
	if e != nil {
		apiError(w, 404, fail("track not found"))
		return
	}
	if r.Method == "GET" {
		loc := findStems(a.dir)
		jsonReply(w, 200, map[string]any{"available": loc.OK, "ready": stemsReady(a.dir, id), "track": id, "stems": stemsPayload(id)})
		return
	}
	if r.Method != "POST" {
		http.NotFound(w, r)
		return
	}
	if stemsReady(a.dir, id) {
		jsonReply(w, 200, map[string]any{"ready": true, "cached": true, "track": id, "stems": stemsPayload(id)})
		return
	}
	loc := findStems(a.dir)
	if !loc.OK {
		apiError(w, 503, fail("нейросеть HT-Demucs не установлена (models/stems: stems.py, htdemucs_fp16weights.onnx, python, ffmpeg)"))
		return
	}
	if !stemsMu.TryLock() {
		apiError(w, 409, fail("разделение на стемы уже выполняется — дождитесь окончания"))
		return
	}
	defer stemsMu.Unlock()
	if stemsReady(a.dir, id) {
		jsonReply(w, 200, map[string]any{"ready": true, "cached": true, "track": id, "stems": stemsPayload(id)})
		return
	}
	t := s.Tracks[id]
	audioFile := audioPath(a.dir, t)
	if _, e = os.Stat(audioFile); e != nil {
		apiError(w, 404, fail("audio file not found"))
		return
	}
	tmp, e := os.MkdirTemp("", "remix-stems-")
	if e != nil {
		apiError(w, 500, e)
		return
	}
	defer os.RemoveAll(tmp)
	inWav := filepath.Join(tmp, "input.wav")
	outDir := filepath.Join(tmp, "wav")
	ffmpeg := findFFmpeg(a.dir)
	start := time.Now()
	ctx, cancel := context.WithTimeout(r.Context(), 25*time.Minute)
	defer cancel()
	run := func(bin string, args ...string) ([]byte, error) {
		cmd := exec.CommandContext(ctx, bin, args...)
		return cmd.CombinedOutput()
	}
	if out, err := run(ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", audioFile, "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", inWav); err != nil {
		apiError(w, 500, fmt.Errorf("ffmpeg: %v (%s)", err, tailText(out)))
		return
	}
	if out, err := run(loc.Python, loc.Script, loc.Model, inWav, outDir); err != nil {
		if ctx.Err() != nil {
			apiError(w, 504, fail("разделение на стемы превысило лимит времени"))
			return
		}
		apiError(w, 500, fmt.Errorf("HT-Demucs: %v (%s)", err, tailText(out)))
		return
	}
	stage := filepath.Join(tmp, "mp3")
	if e = os.MkdirAll(stage, 0700); e != nil {
		apiError(w, 500, e)
		return
	}
	for _, sid := range stemIDs {
		wav := filepath.Join(outDir, sid+".wav")
		if _, e = os.Stat(wav); e != nil {
			apiError(w, 500, fail("модель не создала дорожку "+sid))
			return
		}
		mp3 := filepath.Join(stage, sid+".mp3")
		if out, err := run(ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", wav, "-c:a", "libmp3lame", "-b:a", "192k", mp3); err != nil {
			apiError(w, 500, fmt.Errorf("ffmpeg %s: %v (%s)", sid, err, tailText(out)))
			return
		}
	}
	cache := stemsCacheDir(a.dir, id)
	if e = os.MkdirAll(cache, 0700); e != nil {
		apiError(w, 500, e)
		return
	}
	for _, sid := range stemIDs {
		if e = copyFileAtomic(filepath.Join(stage, sid+".mp3"), filepath.Join(cache, sid+".mp3")); e != nil {
			apiError(w, 500, e)
			return
		}
	}
	jsonReply(w, 200, map[string]any{"ready": true, "cached": false, "track": id, "stems": stemsPayload(id), "elapsedMs": time.Since(start).Milliseconds()})
}

func tailText(b []byte) string {
	s := strings.TrimSpace(string(b))
	if len(s) > 300 {
		s = s[len(s)-300:]
	}
	return s
}

func copyFileAtomic(src, dst string) error {
	in, e := os.Open(src)
	if e != nil {
		return e
	}
	defer in.Close()
	tmp, e := os.CreateTemp(filepath.Dir(dst), "pending-stem-")
	if e != nil {
		return e
	}
	name := tmp.Name()
	defer os.Remove(name)
	if _, e = io.Copy(tmp, in); e != nil {
		tmp.Close()
		return e
	}
	if e = tmp.Sync(); e != nil {
		tmp.Close()
		return e
	}
	if e = tmp.Close(); e != nil {
		return e
	}
	return os.Rename(name, dst)
}
