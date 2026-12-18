package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestParseCommonsResponse(t *testing.T) {
	raw := []byte(`{"query":{"pages":{
		"1":{"title":"File:Wonderful Piano.ogg","imageinfo":[{"url":"https://upload.wikimedia.org/wikipedia/commons/a/a1/Wonderful_Piano.ogg","size":1048576,"mime":"audio/ogg","extmetadata":{"Artist":{"value":"<a href=\"x\">John Doe</a>"},"LicenseShortName":{"value":"CC BY-SA 4.0"},"Duration":{"value":"12.5"}}}]},
		"2":{"title":"File:Bad.mp3","imageinfo":[{"url":"https://evil.example/x.mp3","size":1000,"mime":"audio/mpeg"}]},
		"3":{"title":"File:Photo.jpg","imageinfo":[{"url":"https://upload.wikimedia.org/x.jpg","size":1000,"mime":"image/jpeg"}]},
		"4":{"title":"File:Huge.flac","imageinfo":[{"url":"https://upload.wikimedia.org/huge.flac","size":999999999,"mime":"audio/flac"}]}
	}}}`)
	res, e := parseCommonsResponse(raw)
	if e != nil {
		t.Fatal(e)
	}
	if len(res) != 1 {
		t.Fatalf("want 1 valid result, got %+v", res)
	}
	r := res[0]
	if r.Title != "Wonderful Piano" || r.Artist != "John Doe" || r.License != "CC BY-SA 4.0" || r.Ext != "ogg" || r.SizeMB != 1 || r.Duration != "12.5" {
		t.Fatalf("unexpected result: %+v", r)
	}
	if _, e := parseCommonsResponse([]byte(`not json`)); e == nil {
		t.Fatal("invalid json should fail")
	}
}

func TestAddCatalogFile(t *testing.T) {
	dir := t.TempDir()
	src := filepath.Join(dir, "in.ogg")
	if e := os.WriteFile(src, []byte("OggS-fake-audio-content-1234567890"), 0600); e != nil {
		t.Fatal(e)
	}
	store := filepath.Join(dir, "store")
	idx, hash, existing, e := addCatalogFile(store, src, "ogg", "Wonderful Piano", "John Doe")
	if e != nil || existing || idx != 0 || len(hash) != 64 {
		t.Fatalf("first add: idx=%d hash=%s existing=%v err=%v", idx, hash, existing, e)
	}
	s, e := Load(store)
	if e != nil || len(s.Tracks) != 1 || s.Tracks[0].Title != "Wonderful Piano" || s.Tracks[0].Artist != "John Doe" || s.Tracks[0].Root != 0 || s.Tracks[0].Hash != hash {
		t.Fatalf("state after add: %+v %v", s, e)
	}
	if _, e := os.Stat(filepath.Join(store, "audio", hash+".ogg")); e != nil {
		t.Fatalf("audio blob missing: %v", e)
	}
	idx2, _, existing2, e := addCatalogFile(store, src, "ogg", "Dup", "Dup")
	if e != nil || !existing2 || idx2 != 0 {
		t.Fatalf("duplicate add: idx=%d existing=%v err=%v", idx2, existing2, e)
	}
	if _, _, _, e := addCatalogFile(store, src, "exe", "Bad", "Bad"); e == nil {
		t.Fatal("unsupported extension should fail")
	}
}
