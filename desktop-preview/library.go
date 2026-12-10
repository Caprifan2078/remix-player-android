package main

import (
	"archive/zip"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"unicode/utf8"
)

const maxTracks = 60000
const maxMeta = 64 << 20
const maxFile = 512 << 20
const maxTotal = 64 << 30
const maxState = 256 << 20

var extAllowed = map[string]bool{"mp3": true, "wav": true, "flac": true, "m4a": true, "aac": true, "ogg": true, "opus": true, "mp4": true, "webm": true, "amr": true, "aiff": true, "wma": true, "audio": true}

type Track struct {
	Title    string
	Artist   string
	Lyrics   string
	Favorite bool
	Root     int
	Hash     string
	Ext      string
	Metadata json.RawMessage
}
type Snapshot struct {
	ID       string
	Mapping  []int
	Metadata json.RawMessage
}
type State struct {
	Version      int
	Generation   int
	Tracks       []Track
	Playlists    map[string][]int
	Preferred    map[int]int
	Snapshots    []Snapshot
	Translations map[int][]string
}
type Outcome struct {
	Added, Matched, Conflicts int
	Already                   bool
}
type inputTrack struct {
	Title      *string         `json:"title"`
	Artist     *string         `json:"artist"`
	Lyrics     string          `json:"lyrics"`
	Favorite   bool            `json:"favorite"`
	Group      *int            `json:"group"`
	TempoRatio json.RawMessage `json:"tempoRatio"`
}
type inputMeta struct {
	Tracks       []json.RawMessage          `json:"tracks"`
	Preferred    map[string]int             `json:"preferred"`
	Playlists    map[string][]int           `json:"playlists"`
	Translations map[string][]string        `json:"translations"`
	Grids        map[string]json.RawMessage `json:"grids"`
}

func fail(s string) error { return errors.New(s) }
func validHash(s string) bool {
	b, e := hex.DecodeString(s)
	return e == nil && len(b) == 32 && s == strings.ToLower(s)
}
func index(s string, n int) (int, error) {
	i, e := strconv.Atoi(s)
	if e != nil || i < 0 || i >= n || strconv.Itoa(i) != s {
		return 0, fail("invalid index")
	}
	return i, nil
}
func uniqueJSON(data []byte) error {
	if !utf8.Valid(data) {
		return fail("invalid UTF-8")
	}
	d := json.NewDecoder(bytes.NewReader(data))
	d.UseNumber()
	var walk func(int) error
	walk = func(depth int) error {
		if depth > 64 {
			return fail("JSON nesting limit")
		}
		t, e := d.Token()
		if e != nil {
			return e
		}
		switch t {
		case json.Delim('{'):
			seen := map[string]bool{}
			for d.More() {
				k, e := d.Token()
				if e != nil {
					return e
				}
				s, ok := k.(string)
				if !ok || seen[s] {
					return fail("duplicate JSON key")
				}
				seen[s] = true
				if e = walk(depth + 1); e != nil {
					return e
				}
			}
			end, e := d.Token()
			if e != nil || end != json.Delim('}') {
				return fail("invalid object")
			}
		case json.Delim('['):
			for d.More() {
				if e = walk(depth + 1); e != nil {
					return e
				}
			}
			end, e := d.Token()
			if e != nil || end != json.Delim(']') {
				return fail("invalid array")
			}
		}
		return nil
	}
	if e := walk(0); e != nil {
		return e
	}
	if _, e := d.Token(); e != io.EOF {
		return fail("trailing JSON")
	}
	return nil
}
func decodeMeta(raw []byte, n int) (inputMeta, []inputTrack, error) {
	var m inputMeta
	if e := uniqueJSON(raw); e != nil {
		return m, nil, e
	}
	if e := json.Unmarshal(raw, &m); e != nil {
		return m, nil, e
	}
	if len(m.Tracks) != n || m.Preferred == nil || m.Playlists == nil || len(m.Playlists) > 10000 {
		return m, nil, fail("invalid metadata counts")
	}
	// Go's JSON decoder otherwise treats null scalar references as zero values.
	var strict struct {
		Preferred    map[string]*int      `json:"preferred"`
		Playlists    map[string][]*int    `json:"playlists"`
		Translations map[string][]*string `json:"translations"`
	}
	if e := json.Unmarshal(raw, &strict); e != nil {
		return m, nil, e
	}
	for _, v := range strict.Preferred {
		if v == nil {
			return m, nil, fail("null preferred reference")
		}
	}
	for _, rows := range strict.Playlists {
		for _, v := range rows {
			if v == nil {
				return m, nil, fail("null playlist reference")
			}
		}
	}
	for _, rows := range strict.Translations {
		for _, v := range rows {
			if v == nil {
				return m, nil, fail("null translation")
			}
		}
	}
	tracks := make([]inputTrack, n)
	for i, v := range m.Tracks {
		t := &tracks[i]
		if e := json.Unmarshal(v, t); e != nil {
			return m, nil, e
		}
		if t.Title == nil || t.Artist == nil || t.Group == nil || *t.Group < 0 || *t.Group >= n || len(*t.Title) > 16384 || len(*t.Artist) > 16384 || len(t.Lyrics) > 8_000_000 {
			return m, nil, fail("invalid track record")
		}
	}
	for _, t := range tracks {
		if *tracks[*t.Group].Group != *t.Group {
			return m, nil, fail("invalid group")
		}
	}
	for k, v := range m.Preferred {
		i, e := index(k, n)
		if e != nil || *tracks[i].Group != i || v < 0 || v >= n || *tracks[v].Group != i {
			return m, nil, fail("invalid preferred version")
		}
	}
	for name, rows := range m.Playlists {
		if strings.TrimSpace(name) == "" || len(name) > 320 || rows == nil || len(rows) > n {
			return m, nil, fail("invalid playlist")
		}
		for _, i := range rows {
			if i < 0 || i >= n || *tracks[i].Group != i {
				return m, nil, fail("invalid playlist reference")
			}
		}
	}
	for k, v := range m.Translations {
		if _, e := index(k, n); e != nil || v == nil || len(v) > 2000 {
			return m, nil, fail("invalid translation")
		}
	}
	for k, v := range m.Grids {
		i, e := index(k, n)
		if e != nil || *tracks[i].Group != i || len(v) == 0 || v[0] != '{' {
			return m, nil, fail("invalid grid")
		}
	}
	return m, tracks, nil
}
func emptyState() State {
	return State{Version: 1, Playlists: map[string][]int{}, Preferred: map[int]int{}, Translations: map[int][]string{}}
}
func Load(dir string) (State, error) {
	s := emptyState()
	rows, e := os.ReadDir(dir)
	if os.IsNotExist(e) {
		return s, nil
	}
	if e != nil {
		return s, e
	}
	latest := 0
	path := ""
	for _, r := range rows {
		if r.IsDir() || !strings.HasPrefix(r.Name(), "state-") || !strings.HasSuffix(r.Name(), ".json") {
			continue
		}
		n, e := strconv.Atoi(strings.TrimSuffix(strings.TrimPrefix(r.Name(), "state-"), ".json"))
		if e == nil && n > latest {
			latest = n
			path = filepath.Join(dir, r.Name())
		}
	}
	if path == "" {
		return s, nil
	}
	f, e := os.Open(path)
	if e != nil {
		return s, e
	}
	defer f.Close()
	b, e := io.ReadAll(io.LimitReader(f, maxState+1))
	if e != nil || len(b) > maxState {
		return s, fail("state exceeds limit")
	}
	if e = json.Unmarshal(b, &s); e != nil {
		return s, e
	}
	if s.Version != 1 || s.Generation != latest || len(s.Tracks) > maxTracks || s.Playlists == nil || s.Preferred == nil || s.Translations == nil {
		return s, fail("invalid local library")
	}
	keys := map[string]bool{}
	for i, t := range s.Tracks {
		if t.Root < 0 || t.Root >= len(s.Tracks) || s.Tracks[t.Root].Root != t.Root || !validHash(t.Hash) || !extAllowed[t.Ext] {
			return s, fail("invalid local track")
		}
		k := key(s.Tracks[t.Root].Hash, i == t.Root, t.Hash)
		if keys[k] {
			return s, fail("duplicate local track")
		}
		keys[k] = true
	}
	for _, p := range s.Playlists {
		for _, i := range p {
			if i < 0 || i >= len(s.Tracks) || s.Tracks[i].Root != i {
				return s, fail("invalid local playlist")
			}
		}
	}
	for g, v := range s.Preferred {
		if g < 0 || g >= len(s.Tracks) || v < 0 || v >= len(s.Tracks) || s.Tracks[g].Root != g || s.Tracks[v].Root != g {
			return s, fail("invalid local preference")
		}
	}
	for _, a := range s.Snapshots {
		if !validHash(a.ID) {
			return s, fail("invalid receipt")
		}
		for _, i := range a.Mapping {
			if i < 0 || i >= len(s.Tracks) {
				return s, fail("invalid receipt reference")
			}
		}
	}
	return s, nil
}
func key(root string, orig bool, hash string) string { return root + strconv.FormatBool(orig) + hash }
func audioPath(dir string, t Track) string           { return filepath.Join(dir, "audio", t.Hash+"."+t.Ext) }
func writeState(dir string, s State) error {
	b, e := json.Marshal(s)
	if e != nil {
		return e
	}
	if len(b) > maxState {
		return fail("state exceeds limit")
	}
	f, e := os.CreateTemp(dir, "pending-state-")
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
	return os.Rename(name, filepath.Join(dir, fmt.Sprintf("state-%09d.json", s.Generation)))
}
func readEntry(e *zip.File, max uint64) ([]byte, error) {
	if e.UncompressedSize64 == 0 || e.UncompressedSize64 > max {
		return nil, fail("invalid entry size")
	}
	r, err := e.Open()
	if err != nil {
		return nil, err
	}
	defer r.Close()
	b, err := io.ReadAll(io.LimitReader(r, int64(max)+1))
	if err != nil {
		return nil, err
	}
	if uint64(len(b)) != e.UncompressedSize64 || uint64(len(b)) > max {
		return nil, fail("entry size mismatch")
	}
	return b, nil
}

type ctxReader struct {
	ctx context.Context
	r   io.Reader
}

func (r ctxReader) Read(p []byte) (int, error) {
	if e := r.ctx.Err(); e != nil {
		return 0, e
	}
	return r.r.Read(p)
}
func copyAudio(ctx context.Context, e *zip.File, path string) (string, error) {
	r, err := e.Open()
	if err != nil {
		return "", err
	}
	defer r.Close()
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	if err != nil {
		return "", err
	}
	h := sha256.New()
	n, err := io.CopyBuffer(io.MultiWriter(f, h), io.LimitReader(ctxReader{ctx, r}, int64(e.UncompressedSize64)+1), make([]byte, 128<<10))
	if err == nil && uint64(n) != e.UncompressedSize64 {
		err = fail("audio size mismatch")
	}
	if err == nil {
		err = f.Sync()
	}
	ce := f.Close()
	if err == nil {
		err = ce
	}
	return hex.EncodeToString(h.Sum(nil)), err
}
func verifyBlob(ctx context.Context, path, hash string) error {
	st, e := os.Lstat(path)
	if e != nil {
		return e
	}
	if !st.Mode().IsRegular() || st.Size() <= 0 || st.Size() > maxFile {
		return fail("unsafe existing audio")
	}
	f, e := os.Open(path)
	if e != nil {
		return e
	}
	defer f.Close()
	h := sha256.New()
	if _, e = io.Copy(h, ctxReader{ctx, f}); e != nil {
		return e
	}
	if hex.EncodeToString(h.Sum(nil)) != hash {
		return fail("existing audio damaged")
	}
	return nil
}
func Import(ctx context.Context, dir, archive string, progress func(int, int)) (out Outcome, err error) {
	if err = ctx.Err(); err != nil {
		return
	}
	if err = os.MkdirAll(dir, 0700); err != nil {
		return
	}
	unlock, e := lockStore(dir)
	if e != nil {
		return out, e
	}
	defer unlock()
	s, e := Load(dir)
	if e != nil {
		return out, e
	}
	z, e := zip.OpenReader(archive)
	if e != nil {
		return out, e
	}
	defer z.Close()
	rows := z.File
	if len(rows) < 4 || len(rows) > maxTracks+3 || rows[0].Name != "remix-backup-v1" || rows[1].Name != "library.json" || rows[len(rows)-1].Name != "complete" {
		return out, fail("invalid Remix backup")
	}
	for _, f := range rows {
		if f.FileInfo().IsDir() || f.Flags&1 != 0 || f.Mode()&os.ModeSymlink != 0 {
			return out, fail("unsupported ZIP entry")
		}
	}
	marker, e := readEntry(rows[0], 8)
	if e != nil {
		return out, e
	}
	n, e := strconv.Atoi(string(marker))
	if e != nil || n < 1 || n > maxTracks || strconv.Itoa(n) != string(marker) || len(rows) != n+3 {
		return out, fail("invalid audio count")
	}
	end, e := readEntry(rows[n+2], 4)
	if e != nil || string(end) != "RPB\x01" {
		return out, fail("incomplete backup")
	}
	raw, e := readEntry(rows[1], maxMeta)
	if e != nil {
		return out, e
	}
	m, tracks, e := decodeMeta(raw, n)
	if e != nil {
		return out, e
	}
	exts := make([]string, n)
	var total uint64
	for i, f := range rows[2 : n+2] {
		ext := strings.TrimPrefix(filepath.Ext(f.Name), ".")
		if !extAllowed[ext] || f.Name != fmt.Sprintf("audio/%d.%s", i, ext) || f.UncompressedSize64 == 0 || f.UncompressedSize64 > maxFile {
			return out, fail("invalid audio entry")
		}
		total += f.UncompressedSize64
		if total > maxTotal {
			return out, fail("archive too large")
		}
		exts[i] = ext
	}
	stage, e := os.MkdirTemp(dir, "pending-import-")
	if e != nil {
		return out, e
	}
	defer os.RemoveAll(stage)
	hashes := make([]string, n)
	receipt := sha256.New()
	receipt.Write([]byte("remix-backup-v1\x00"))
	mh := sha256.Sum256(raw)
	receipt.Write(mh[:])
	for i, f := range rows[2 : n+2] {
		h, e := copyAudio(ctx, f, filepath.Join(stage, strconv.Itoa(i)))
		if e != nil {
			return out, e
		}
		hashes[i] = h
		receipt.Write([]byte(f.Name + "\x00"))
		hb, _ := hex.DecodeString(h)
		receipt.Write(hb)
		if progress != nil {
			progress(i+1, n)
		}
	}
	if e = ctx.Err(); e != nil {
		return out, e
	}
	id := hex.EncodeToString(receipt.Sum(nil))
	for _, a := range s.Snapshots {
		if a.ID == id {
			for _, j := range a.Mapping {
				if e = verifyBlob(ctx, audioPath(dir, s.Tracks[j]), s.Tracks[j].Hash); e != nil {
					return out, e
				}
			}
			return Outcome{Matched: n, Already: true}, nil
		}
	}
	incomingKeys := map[string]bool{}
	for i, t := range tracks {
		k := key(hashes[*t.Group], i == *t.Group, hashes[i])
		if incomingKeys[k] {
			return out, fail("ambiguous duplicate original or remix")
		}
		incomingKeys[k] = true
	}
	existing := map[string]int{}
	for i, t := range s.Tracks {
		existing[key(s.Tracks[t.Root].Hash, t.Root == i, t.Hash)] = i
	}
	mapping := make([]int, n)
	newRows := map[int]int{}
	for pass := 0; pass < 2; pass++ {
		for i, t := range tracks {
			orig := *t.Group == i
			if orig != (pass == 0) {
				continue
			}
			k := key(hashes[*t.Group], orig, hashes[i])
			if j, ok := existing[k]; ok {
				mapping[i] = j
				out.Matched++
				p := s.Tracks[j]
				if p.Title != *t.Title || p.Artist != *t.Artist || p.Lyrics != t.Lyrics || p.Favorite != t.Favorite {
					out.Conflicts++
				}
				if e = verifyBlob(ctx, audioPath(dir, p), p.Hash); e != nil {
					return out, e
				}
				continue
			}
			j := len(s.Tracks)
			if j >= maxTracks {
				return out, fail("library track limit")
			}
			root := j
			if !orig {
				root = mapping[*t.Group]
			}
			s.Tracks = append(s.Tracks, Track{Title: *t.Title, Artist: *t.Artist, Lyrics: t.Lyrics, Favorite: t.Favorite, Root: root, Hash: hashes[i], Ext: exts[i], Metadata: m.Tracks[i]})
			mapping[i] = j
			existing[k] = j
			newRows[j] = i
			out.Added++
		}
	}
	for k, v := range m.Preferred {
		i, _ := index(k, n)
		g, j := mapping[i], mapping[v]
		if old, ok := s.Preferred[g]; !ok {
			s.Preferred[g] = j
		} else if old != j {
			out.Conflicts++
		}
	}
	for name, rows := range m.Playlists {
		old := s.Playlists[name]
		seen := map[int]bool{}
		for _, i := range old {
			seen[i] = true
		}
		for _, i := range rows {
			j := mapping[i]
			if !seen[j] {
				old = append(old, j)
				seen[j] = true
			}
		}
		s.Playlists[name] = old
	}
	for k, v := range m.Translations {
		i, _ := index(k, n)
		j := mapping[i]
		t := tracks[i]
		p := s.Tracks[j]
		if t.Lyrics != p.Lyrics || (strings.TrimSpace(t.Lyrics) == "" && (tracks[*t.Group].Lyrics != s.Tracks[p.Root].Lyrics || !sameTempo(t.TempoRatio, p.Metadata))) {
			out.Conflicts++
			continue
		}
		if old, ok := s.Translations[j]; !ok {
			s.Translations[j] = v
		} else if !equalStrings(old, v) {
			out.Conflicts++
		}
	}
	s.Snapshots = append(s.Snapshots, Snapshot{ID: id, Mapping: mapping, Metadata: raw})
	s.Generation++
	if e = os.MkdirAll(filepath.Join(dir, "audio"), 0700); e != nil {
		return out, e
	}
	created := []string{}
	committed := false
	defer func() {
		if !committed {
			for _, p := range created {
				os.Remove(p)
			}
		}
	}()
	for j, i := range newRows {
		if e = ctx.Err(); e != nil {
			return out, e
		}
		p := audioPath(dir, s.Tracks[j])
		if _, e = os.Lstat(p); e == nil {
			if e = verifyBlob(ctx, p, s.Tracks[j].Hash); e != nil {
				return out, e
			}
			continue
		} else if !os.IsNotExist(e) {
			return out, e
		}
		if e = os.Rename(filepath.Join(stage, strconv.Itoa(i)), p); e != nil {
			return out, e
		}
		created = append(created, p)
	}
	if e = ctx.Err(); e != nil {
		return out, e
	}
	if e = writeState(dir, s); e != nil {
		return out, e
	}
	committed = true
	return out, nil
}
func equalStrings(a, b []string) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}
func sameTempo(a json.RawMessage, metadata json.RawMessage) bool {
	var t inputTrack
	if json.Unmarshal(metadata, &t) != nil {
		return false
	}
	return bytes.Equal(a, t.TempoRatio)
}
