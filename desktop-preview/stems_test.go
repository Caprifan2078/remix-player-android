package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestStemsReadyAndPayload(t *testing.T) {
	dir := t.TempDir()
	if stemsReady(dir, 0) {
		t.Fatal("empty store should not be ready")
	}
	cache := stemsCacheDir(dir, 0)
	if e := os.MkdirAll(cache, 0700); e != nil {
		t.Fatal(e)
	}
	for _, sid := range stemIDs {
		if e := os.WriteFile(filepath.Join(cache, sid+".mp3"), []byte("fake-mp3-data"), 0600); e != nil {
			t.Fatal(e)
		}
	}
	if !stemsReady(dir, 0) {
		t.Fatal("all four stems present should be ready")
	}
	if stemsReady(dir, 1) {
		t.Fatal("other track must not be ready")
	}
	payload := stemsPayload(0)
	if len(payload) != 4 {
		t.Fatalf("payload len %d", len(payload))
	}
	seen := map[string]bool{}
	for _, row := range payload {
		seen[row["id"]] = true
		if row["url"] != "api/stems/0/"+row["id"] {
			t.Fatalf("bad url %q", row["url"])
		}
	}
	for _, sid := range stemIDs {
		if !seen[sid] {
			t.Fatalf("missing stem %s", sid)
		}
	}
}

func TestCopyFileAtomic(t *testing.T) {
	dir := t.TempDir()
	src := filepath.Join(dir, "src.bin")
	dst := filepath.Join(dir, "dst.bin")
	if e := os.WriteFile(src, []byte("hello stem"), 0600); e != nil {
		t.Fatal(e)
	}
	if e := copyFileAtomic(src, dst); e != nil {
		t.Fatal(e)
	}
	b, e := os.ReadFile(dst)
	if e != nil || string(b) != "hello stem" {
		t.Fatalf("copy mismatch: %q %v", b, e)
	}
}
