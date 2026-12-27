package main

import (
	"bytes"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestLyricsOverridesStore(t *testing.T) {
	dir := t.TempDir()
	m, e := loadLyricsOverrides(dir)
	if e != nil || len(m) != 0 {
		t.Fatalf("empty store: %v %v", m, e)
	}
	m["3"] = lyricOverride{Lyrics: "[00:01.00] Привет", Source: "manual"}
	if e = saveLyricsOverrides(dir, m); e != nil {
		t.Fatal(e)
	}
	if ov, ok := lyricOverrideFor(dir, 3); !ok || ov.Lyrics != "[00:01.00] Привет" || ov.Source != "manual" {
		t.Fatalf("override roundtrip: %+v %v", ov, ok)
	}
	if _, ok := lyricOverrideFor(dir, 4); ok {
		t.Fatal("unexpected override for 4")
	}
	delete(m, "3")
	if e = saveLyricsOverrides(dir, m); e != nil {
		t.Fatal(e)
	}
	if _, ok := lyricOverrideFor(dir, 3); ok {
		t.Fatal("override not removed")
	}
}

func TestRankLyricCandidates(t *testing.T) {
	arr := []lrcCandidate{
		{ID: 1, TrackName: "Ночь", ArtistName: "Андрей Губин", Duration: 221, PlainLyrics: "plain"},
		{ID: 2, TrackName: "Ночь", ArtistName: "Андрей Губин", Duration: 220, SyncedLyrics: "[00:01.00] synced", PlainLyrics: "plain"},
		{ID: 3, TrackName: "Ночь", ArtistName: "Другой", Duration: 100, SyncedLyrics: "[00:01.00] other"},
		{ID: 4, TrackName: "Ночь", ArtistName: "Андрей Губин", Duration: 221, Instrumental: true, SyncedLyrics: "[00:01.00] inst"},
		{ID: 5, TrackName: "Ночь", ArtistName: "Андрей Губин", Duration: 221},
	}
	out := rankLyricCandidates(arr, "Ночь", "Андрей Губин", 221, 5)
	if len(out) != 3 {
		t.Fatalf("got %d candidates: %+v", len(out), out)
	}
	if out[0].ID != 2 || out[1].ID != 1 || out[2].ID != 3 {
		t.Fatalf("bad order: %+v", out)
	}
	if out[0].SyncedLyrics == "" {
		t.Fatal("expected synced lyrics first")
	}
}

func TestLyricsHTTPOverride(t *testing.T) {
	dir := t.TempDir()
	s := emptyState()
	s.Generation = 1
	s.Tracks = []Track{{Title: "Ночь", Artist: "Андрей Губин", Root: 0, Hash: strings.Repeat("a", 64), Ext: "mp3"}}
	if e := writeState(dir, s); e != nil {
		t.Fatal(e)
	}
	a := newApp(dir, "tok", "")
	ts := httptest.NewServer(a)
	defer ts.Close()
	a.host = strings.TrimPrefix(ts.URL, "http://")
	base := ts.URL + "/tok/"

	do := func(method, path, body string) *http.Response {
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
		return resp
	}
	resp := do("POST", "api/track/0/lyrics", `{"lyrics":"[00:01.00] Привет","source":"manual"}`)
	if resp.StatusCode != 200 {
		t.Fatalf("save status %d", resp.StatusCode)
	}
	resp.Body.Close()
	resp = do("GET", "api/track/0", "")
	var got struct {
		Lyrics string `json:"lyrics"`
		Source string `json:"source"`
	}
	if e := json.NewDecoder(resp.Body).Decode(&got); e != nil {
		t.Fatal(e)
	}
	resp.Body.Close()
	if got.Lyrics != "[00:01.00] Привет" || got.Source != "manual" {
		t.Fatalf("override not served: %+v", got)
	}
	resp = do("POST", "api/track/0/lyrics", `{"lyrics":""}`)
	if resp.StatusCode != 200 {
		t.Fatalf("clear status %d", resp.StatusCode)
	}
	resp.Body.Close()
	resp = do("GET", "api/track/0", "")
	if e := json.NewDecoder(resp.Body).Decode(&got); e != nil {
		t.Fatal(e)
	}
	resp.Body.Close()
	if got.Lyrics != "" {
		t.Fatalf("override not cleared: %+v", got)
	}
}

func TestLyricsOverrideDropsStaleTranslation(t *testing.T) {
	dir := t.TempDir()
	s := emptyState()
	s.Generation = 1
	s.Tracks = []Track{{Title: "Ночь", Artist: "Андрей Губин", Root: 0, Hash: strings.Repeat("a", 64), Ext: "mp3"}}
	s.Translations[0] = []string{"Hello"}
	if e := writeState(dir, s); e != nil {
		t.Fatal(e)
	}
	a := newApp(dir, "tok", "")
	ts := httptest.NewServer(a)
	defer ts.Close()
	a.host = strings.TrimPrefix(ts.URL, "http://")
	base := ts.URL + "/tok/"
	do := func(method, path, body string) *http.Response {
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
		return resp
	}
	readTrack := func() (string, []string) {
		resp := do("GET", "api/track/0", "")
		defer resp.Body.Close()
		var got struct {
			Lyrics      string   `json:"lyrics"`
			Translation []string `json:"translation"`
		}
		if e := json.NewDecoder(resp.Body).Decode(&got); e != nil {
			t.Fatal(e)
		}
		return got.Lyrics, got.Translation
	}
	// A new text must not inherit the translation of the old base text.
	resp := do("POST", "api/track/0/lyrics", `{"lyrics":"[00:01.00] Новый текст","source":"manual"}`)
	if resp.StatusCode != 200 {
		t.Fatalf("save status %d", resp.StatusCode)
	}
	resp.Body.Close()
	lyric, tr := readTrack()
	if lyric != "[00:01.00] Новый текст" || len(tr) != 0 {
		t.Fatalf("stale translation served: %q %v", lyric, tr)
	}
	// Re-saving identical text keeps its translation.
	if e := saveLyricsOverrides(dir, map[string]lyricOverride{"0": {Lyrics: lyric, Source: "manual", Translation: []string{"New text"}}}); e != nil {
		t.Fatal(e)
	}
	resp = do("POST", "api/track/0/lyrics", `{"lyrics":"[00:01.00] Новый текст","source":"whisper"}`)
	if resp.StatusCode != 200 {
		t.Fatalf("re-save status %d", resp.StatusCode)
	}
	resp.Body.Close()
	_, tr = readTrack()
	if len(tr) != 1 || tr[0] != "New text" {
		t.Fatalf("translation lost on identical text: %v", tr)
	}
	// Editing the text invalidates the stored translation.
	resp = do("POST", "api/track/0/lyrics", `{"lyrics":"[00:01.00] Другой текст","source":"manual"}`)
	if resp.StatusCode != 200 {
		t.Fatalf("edit status %d", resp.StatusCode)
	}
	resp.Body.Close()
	_, tr = readTrack()
	if len(tr) != 0 {
		t.Fatalf("translation survived a text edit: %v", tr)
	}
}

func TestLyricLinesForTranslation(t *testing.T) {
	raw := "[ar:Test]\n[00:23.19] <00:23.19>Нет, <00:23.80>я\n[01:05.50] строка два\n\n[00:01.00] <00:01.00>Hello"
	got := lyricLinesForTranslation(raw)
	want := []string{"Нет, я", "строка два", "Hello"}
	if len(got) != len(want) {
		t.Fatalf("got %q", got)
	}
	for i := range want {
		if got[i] != want[i] {
			t.Fatalf("line %d: %q != %q", i, got[i], want[i])
		}
	}
	if detectTextLang(strings.Join(got, " ")) != "ru" {
		t.Fatal("expected ru detection")
	}
	if detectTextLang("Hello world") != "en" {
		t.Fatal("expected en detection")
	}
	if cleanLang("EN") != "en" || cleanLang("ru;drop") != "" {
		t.Fatal("cleanLang validation")
	}
}

func TestWhisperJSONToLRC(t *testing.T) {
	data := []byte(`{"transcription":[{"offsets":{"from":23130,"to":26000},"text":" -Нет, я не буду","tokens":[{"text":"[_BEG_]","offsets":{"from":0,"to":0}},{"text":" -","offsets":{"from":23130,"to":23130}},{"text":"Нет","offsets":{"from":23190,"to":23520}},{"text":",","offsets":{"from":23550,"to":23800}},{"text":" я","offsets":{"from":23800,"to":23930}},{"text":" не","offsets":{"from":23930,"to":24200}}]}]}`)
	lrc, n := whisperJSONToLRC(data)
	want := "[00:23.19] <00:23.19>Нет, <00:23.80>я <00:23.93>не"
	if n != 1 || lrc != want {
		t.Fatalf("got %d %q want %q", n, lrc, want)
	}
	if _, n := whisperJSONToLRC([]byte(`{"transcription":[]}`)); n != 0 {
		t.Fatal("empty json should give 0 lines")
	}
}

func TestSRTToLRC(t *testing.T) {
	srt := "1\r\n00:00:23,000 --> 00:00:26,000\r\n- Нет, я не буду говорить,\r\n\r\n2\r\n00:01:05,500 --> 00:01:07,000\r\nстрока два\r\n\r\n3\r\n00:01:07,000 --> 00:01:08,000\r\nстрока два\r\n"
	lrc, n := srtToLRC(srt)
	if n != 2 {
		t.Fatalf("want 2 lines, got %d: %q", n, lrc)
	}
	want := "[00:23.00] Нет, я не буду говорить,\n[01:05.50] строка два"
	if lrc != want {
		t.Fatalf("lrc mismatch:\n%q\nwant\n%q", lrc, want)
	}
	if _, n := srtToLRC(""); n != 0 {
		t.Fatal("empty srt should produce 0 lines")
	}
}
