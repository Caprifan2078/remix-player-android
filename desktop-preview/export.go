package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

var exportMu sync.Mutex

const maxExportBody = 400 << 20

func findFFmpeg(storeDir string) string {
	cands := []string{}
	if v := strings.TrimSpace(os.Getenv("REMIX_FFMPEG")); v != "" {
		cands = append(cands, v)
	}
	cands = append(cands, filepath.Join(storeDir, "models", "ffmpeg", "ffmpeg.exe"))
	if base, e := os.UserConfigDir(); e == nil {
		cands = append(cands, filepath.Join(base, "RemixPlayerImportPreview", "models", "ffmpeg", "ffmpeg.exe"))
	}
	for _, p := range cands {
		if st, e := os.Stat(p); e == nil && !st.IsDir() {
			return p
		}
	}
	if p, e := exec.LookPath("ffmpeg.exe"); e == nil {
		return p
	}
	if p, e := exec.LookPath("ffmpeg"); e == nil {
		return p
	}
	return ""
}

func (a *app) exportStatus(w http.ResponseWriter, r *http.Request) {
	bin := findFFmpeg(a.dir)
	jsonReply(w, 200, map[string]any{"available": bin != "", "formats": []string{"mp3", "flac"}})
}

func (a *app) exportConvert(w http.ResponseWriter, r *http.Request) {
	format := strings.ToLower(strings.TrimSpace(r.URL.Query().Get("format")))
	if format != "mp3" && format != "flac" {
		apiError(w, 400, fail("поддерживаются форматы mp3 и flac"))
		return
	}
	bin := findFFmpeg(a.dir)
	if bin == "" {
		apiError(w, 503, fail("ffmpeg не установлен (models/ffmpeg/ffmpeg.exe)"))
		return
	}
	if !exportMu.TryLock() {
		apiError(w, 409, fail("конвертация уже выполняется — подождите"))
		return
	}
	defer exportMu.Unlock()
	tmp, e := os.MkdirTemp("", "remix-export-")
	if e != nil {
		apiError(w, 500, e)
		return
	}
	defer os.RemoveAll(tmp)
	inPath := filepath.Join(tmp, "input.webm")
	in, e := os.Create(inPath)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	body := http.MaxBytesReader(w, r.Body, maxExportBody)
	n, e := io.Copy(in, body)
	if e != nil {
		in.Close()
		var tooLarge *http.MaxBytesError
		if errors.As(e, &tooLarge) {
			apiError(w, 413, fail("аудио больше 400 МБ"))
		} else {
			apiError(w, 400, e)
		}
		return
	}
	if e = in.Close(); e != nil {
		apiError(w, 500, e)
		return
	}
	if n < 64 {
		apiError(w, 400, fail("пустая запись"))
		return
	}
	outPath := filepath.Join(tmp, "output."+format)
	args := []string{"-y", "-hide_banner", "-loglevel", "error", "-i", inPath, "-vn", "-map_metadata", "-1"}
	if format == "mp3" {
		args = append(args, "-codec:a", "libmp3lame", "-b:a", "320k", outPath)
	} else {
		args = append(args, "-codec:a", "flac", "-compression_level", "5", outPath)
	}
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Minute)
	defer cancel()
	cmd := exec.CommandContext(ctx, bin, args...)
	out, runErr := cmd.CombinedOutput()
	if runErr != nil {
		msg := strings.TrimSpace(string(out))
		if len(msg) > 300 {
			msg = msg[len(msg)-300:]
		}
		if ctx.Err() != nil {
			apiError(w, 504, fail("конвертация превысила лимит времени"))
			return
		}
		apiError(w, 500, fmt.Errorf("ffmpeg: %v (%s)", runErr, msg))
		return
	}
	f, e := os.Open(outPath)
	if e != nil {
		apiError(w, 500, fail("ffmpeg не создал файл"))
		return
	}
	defer f.Close()
	st, e := f.Stat()
	if e != nil || st.Size() == 0 {
		apiError(w, 500, fail("ffmpeg не создал файл"))
		return
	}
	typ, ext := "audio/mpeg", "mp3"
	if format == "flac" {
		typ, ext = "audio/flac", "flac"
	}
	w.Header().Set("Content-Type", typ)
	w.Header().Set("Content-Disposition", `attachment; filename="remix.`+ext+`"`)
	w.Header().Set("Content-Length", fmt.Sprintf("%d", st.Size()))
	w.WriteHeader(200)
	_, _ = io.Copy(w, f)
}
