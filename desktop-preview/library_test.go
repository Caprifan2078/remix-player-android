package main

import (
	"archive/zip"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"testing"
)

func fixture(t *testing.T, name string, audio []string, groups []int, bad bool) string {
	t.Helper()
	p := filepath.Join(t.TempDir(), name)
	f, e := os.Create(p)
	if e != nil {
		t.Fatal(e)
	}
	w := zip.NewWriter(f)
	put := func(n, s string) {
		x, e := w.Create(n)
		if e != nil {
			t.Fatal(e)
		}
		if _, e = x.Write([]byte(s)); e != nil {
			t.Fatal(e)
		}
	}
	tracks := []map[string]any{}
	for i, g := range groups {
		tracks = append(tracks, map[string]any{"title": fmt.Sprint("Песня ", i), "artist": "Тест", "group": g, "favorite": i == 0, "lyrics": "Текст"})
	}
	m, _ := json.Marshal(map[string]any{"tracks": tracks, "preferred": map[string]int{"0": 0}, "playlists": map[string][]int{"Плейлист": {0}}})
	put("remix-backup-v1", fmt.Sprint(len(audio)))
	put("library.json", string(m))
	for i, s := range audio {
		put(fmt.Sprintf("audio/%d.mp3", i), s)
	}
	if !bad {
		put("complete", "RPB\x01")
	}
	if e = w.Close(); e != nil {
		t.Fatal(e)
	}
	f.Close()
	return p
}
func TestImportMergeRestart(t *testing.T) {
	dir := t.TempDir()
	a := fixture(t, "a.zip", []string{"original", "remix-a"}, []int{0, 0}, false)
	b := fixture(t, "b.zip", []string{"original", "remix-a", "remix-b"}, []int{0, 0, 0}, false)
	r, e := Import(context.Background(), dir, a, nil)
	if e != nil || r.Added != 2 {
		t.Fatalf("%+v %v", r, e)
	}
	r, e = Import(context.Background(), dir, b, nil)
	if e != nil || r.Added != 1 || r.Matched != 2 {
		t.Fatalf("%+v %v", r, e)
	}
	r, e = Import(context.Background(), dir, b, nil)
	if e != nil || r.Added != 0 || !r.Already {
		t.Fatalf("%+v %v", r, e)
	}
	s, e := Load(dir)
	if e != nil || len(s.Tracks) != 3 || s.Tracks[2].Root != 0 || len(s.Playlists["Плейлист"]) != 1 || !s.Tracks[0].Favorite {
		t.Fatalf("%+v %v", s, e)
	}
	entries, _ := os.ReadDir(filepath.Join(dir, "audio"))
	if len(entries) != 3 {
		t.Fatalf("%d physical files", len(entries))
	}
}
func TestRejectAndCancel(t *testing.T) {
	dir := t.TempDir()
	good := fixture(t, "a.zip", []string{"original", "remix-a"}, []int{0, 0}, false)
	if _, e := Import(context.Background(), dir, good, nil); e != nil {
		t.Fatal(e)
	}
	for _, a := range []string{fixture(t, "bad.zip", []string{"x", "y"}, []int{0, 1}, true), fixture(t, "group.zip", []string{"x", "y"}, []int{1, 0}, false), fixture(t, "dup.zip", []string{"root", "x", "x"}, []int{0, 0, 0}, false), fixture(t, "dup2.zip", []string{"x", "x"}, []int{0, 1}, false)} {
		if _, e := Import(context.Background(), dir, a, nil); e == nil {
			t.Fatal("accepted invalid", a)
		}
	}
	ctx, cancel := context.WithCancel(context.Background())
	a := fixture(t, "c.zip", []string{"new", "new remix"}, []int{0, 0}, false)
	if _, e := Import(ctx, dir, a, func(n, total int) { cancel() }); e == nil {
		t.Fatal("cancel accepted")
	}
	s, e := Load(dir)
	if e != nil || len(s.Tracks) != 2 {
		t.Fatal(s, e)
	}
	entries, _ := os.ReadDir(filepath.Join(dir, "audio"))
	if len(entries) != 2 {
		t.Fatalf("orphan %d", len(entries))
	}
}
func TestGroupScopedIdentity(t *testing.T) {
	dir := t.TempDir()
	a := fixture(t, "a.zip", []string{"root-a", "same-remix", "root-b", "same-remix"}, []int{0, 0, 2, 2}, false)
	if _, e := Import(context.Background(), dir, a, nil); e != nil {
		t.Fatal(e)
	}
	s, e := Load(dir)
	if e != nil || len(s.Tracks) != 4 || s.Tracks[3].Root != 1 {
		t.Fatal(s, e)
	}
	entries, _ := os.ReadDir(filepath.Join(dir, "audio"))
	if len(entries) != 3 {
		t.Fatal("physical dedup failed")
	}
}

func TestRejectNullAndDuplicateReferences(t *testing.T) {
	for _, meta := range []string{
		`{"tracks":[{"title":"x","artist":"y","group":0}],"preferred":{"0":null},"playlists":{}}`,
		`{"tracks":[{"title":"x","artist":"y","group":0}],"preferred":{},"playlists":{"x":[null]}}`,
		`{"tracks":[{"title":"x","artist":"y","group":0}],"preferred":{},"playlists":{},"translations":{"0":[null]}}`,
		`{"tracks":[{"title":"x","title":"z","artist":"y","group":0}],"preferred":{},"playlists":{}}`,
	} {
		if _, _, e := decodeMeta([]byte(meta), 1); e == nil {
			t.Errorf("accepted invalid %s", meta)
		}
	}
}
func TestLockAndCorruptExisting(t *testing.T) {
	dir := t.TempDir()
	a := fixture(t, "a.zip", []string{"a", "b"}, []int{0, 0}, false)
	if _, e := Import(context.Background(), dir, a, nil); e != nil {
		t.Fatal(e)
	}
	unlock, e := lockStore(dir)
	if e != nil {
		t.Fatal(e)
	}
	if _, e = Import(context.Background(), dir, a, nil); e == nil {
		unlock()
		t.Fatal("concurrent import")
	}
	unlock()
	s, e := Load(dir)
	if e != nil {
		t.Fatal(e)
	}
	p := audioPath(dir, s.Tracks[0])
	if e = os.WriteFile(p, []byte("c"), 0600); e != nil {
		t.Fatal(e)
	}
	if _, e = Import(context.Background(), dir, a, nil); e == nil {
		t.Fatal("corrupt local file accepted")
	}
	s, e = Load(dir)
	if e != nil || s.Generation != 1 {
		t.Fatal(e, s.Generation)
	}
}
func TestDamagedArchiveCRC(t *testing.T) {
	p := fixture(t, "a.zip", []string{"original", "remix"}, []int{0, 0}, false)
	raw, e := os.ReadFile(p)
	if e != nil {
		t.Fatal(e)
	}
	z, e := zip.OpenReader(p)
	if e != nil {
		t.Fatal(e)
	}
	offset, e := z.File[2].DataOffset()
	z.Close()
	if e != nil {
		t.Fatal(e)
	}
	raw[offset] ^= 0xff
	if e = os.WriteFile(p, raw, 0600); e != nil {
		t.Fatal(e)
	}
	dir := t.TempDir()
	if _, e = Import(context.Background(), dir, p, nil); e == nil {
		t.Fatal("bad CRC accepted")
	}
	s, e := Load(dir)
	if e != nil || len(s.Tracks) != 0 {
		t.Fatal(e)
	}
}
