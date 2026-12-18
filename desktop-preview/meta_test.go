package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestUserMetaStore(t *testing.T) {
	dir := t.TempDir()
	m, e := loadUserMeta(dir)
	if e != nil || m.Favorites == nil || m.Playlists == nil {
		t.Fatalf("empty meta: %+v %v", m, e)
	}
	m.Favorites["2"] = true
	m.Playlists["Мои"] = []int{0, 3}
	m.DeletedPlaylists = []string{"Старый"}
	if e = saveUserMeta(dir, m); e != nil {
		t.Fatal(e)
	}
	got, e := loadUserMeta(dir)
	if e != nil {
		t.Fatal(e)
	}
	if !got.Favorites["2"] || len(got.Playlists["Мои"]) != 2 || got.Playlists["Мои"][1] != 3 || len(got.DeletedPlaylists) != 1 {
		t.Fatalf("roundtrip mismatch: %+v", got)
	}
}

func TestMetaHTTPFavoritesAndPlaylists(t *testing.T) {
	dir := t.TempDir()
	s := emptyState()
	s.Generation = 1
	s.Tracks = []Track{
		{Title: "A", Artist: "X", Root: 0, Hash: strings.Repeat("a", 64), Ext: "mp3"},
		{Title: "B", Artist: "Y", Root: 1, Hash: strings.Repeat("b", 64), Ext: "mp3"},
		{Title: "A remix", Artist: "X", Root: 0, Hash: strings.Repeat("c", 64), Ext: "mp3"},
	}
	s.Playlists = map[string][]int{"Импорт": {0}}
	if e := writeState(dir, s); e != nil {
		t.Fatal(e)
	}
	a := newApp(dir, "tok", "")
	ts := httptest.NewServer(a)
	defer ts.Close()
	a.host = strings.TrimPrefix(ts.URL, "http://")
	base := ts.URL + "/tok/"
	do := func(method, path, body string) (int, []byte) {
		req, e := http.NewRequest(method, base+path, bytes.NewBufferString(body))
		if e != nil {
			t.Fatal(e)
		}
		req.Header.Set("X-Remix-Request", "1")
		req.Header.Set("Content-Type", "application/json")
		resp, e := http.DefaultClient.Do(req)
		if e != nil {
			t.Fatal(e)
		}
		defer resp.Body.Close()
		var buf bytes.Buffer
		_, _ = buf.ReadFrom(resp.Body)
		return resp.StatusCode, buf.Bytes()
	}
	type lib struct {
		Tracks []struct {
			Title, Artist string
			Favorite      bool
			Root          int
		}
		Playlists map[string][]int
	}
	getLib := func() lib {
		code, b := do("GET", "api/library", "")
		if code != 200 {
			t.Fatalf("library %d", code)
		}
		var l lib
		if e := json.Unmarshal(b, &l); e != nil {
			t.Fatal(e)
		}
		return l
	}
	l := getLib()
	if l.Tracks[1].Favorite || len(l.Playlists["Импорт"]) != 1 {
		t.Fatalf("initial library: %+v", l)
	}
	if code, b := do("POST", "api/track/1/favorite", `{"favorite":true}`); code != 200 {
		t.Fatalf("favorite %d %s", code, b)
	}
	if l = getLib(); !l.Tracks[1].Favorite || l.Tracks[0].Favorite {
		t.Fatalf("favorite not merged: %+v", l.Tracks)
	}
	if code, _ := do("POST", "api/playlists", `{"action":"create","name":"Мои"}`); code != 200 {
		t.Fatalf("create %d", code)
	}
	if code, _ := do("POST", "api/playlists", `{"action":"add","name":"Мои","root":0}`); code != 200 {
		t.Fatalf("add %d", code)
	}
	if code, _ := do("POST", "api/playlists", `{"action":"add","name":"Мои","root":2}`); code != 400 {
		t.Fatalf("non-root add should be 400, got %d", code)
	}
	if code, _ := do("POST", "api/playlists", `{"action":"add","name":"Импорт","root":1}`); code != 200 {
		t.Fatalf("add to imported %d", code)
	}
	if code, _ := do("POST", "api/playlists", `{"action":"remove","name":"Импорт","root":0}`); code != 200 {
		t.Fatalf("remove %d", code)
	}
	l = getLib()
	if len(l.Playlists["Мои"]) != 1 || l.Playlists["Мои"][0] != 0 {
		t.Fatalf("user playlist: %+v", l.Playlists)
	}
	if len(l.Playlists["Импорт"]) != 1 || l.Playlists["Импорт"][0] != 1 {
		t.Fatalf("imported playlist override: %+v", l.Playlists)
	}
	if code, _ := do("POST", "api/playlists", `{"action":"delete","name":"Импорт"}`); code != 200 {
		t.Fatalf("delete %d", code)
	}
	l = getLib()
	if _, ok := l.Playlists["Импорт"]; ok {
		t.Fatalf("deleted imported playlist still visible: %+v", l.Playlists)
	}
	if code, _ := do("POST", "api/playlists", `{"action":"create","name":"Импорт"}`); code != 200 {
		t.Fatalf("recreate deleted playlist %d", code)
	}
}
