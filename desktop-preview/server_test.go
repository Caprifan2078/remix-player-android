package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

func TestLocalAPI(t *testing.T) {
	dir := t.TempDir()
	app := newApp(dir, "test-secret", "127.0.0.1:1234")
	req := func(method, path, body string, authorized bool) *httptest.ResponseRecorder {
		r := httptest.NewRequest(method, "http://127.0.0.1:1234"+path, strings.NewReader(body))
		if authorized {
			r.Header.Set("X-Remix-Request", "1")
		}
		w := httptest.NewRecorder()
		app.ServeHTTP(w, r)
		return w
	}
	if w := req("GET", "/api/library", "", false); w.Code != 404 {
		t.Fatal(w.Code)
	}
	if w := req("POST", "/test-secret/api/import", "bad", false); w.Code != 403 {
		t.Fatal(w.Code)
	}
	p := fixture(t, "a.zip", []string{"original", "remix"}, []int{0, 0}, false)
	b, _ := os.ReadFile(p)
	for i := 0; i < 2; i++ {
		w := req("POST", "/test-secret/api/import", string(b), true)
		if w.Code != 200 {
			t.Fatal(w.Code, w.Body.String())
		}
		var o Outcome
		if json.Unmarshal(w.Body.Bytes(), &o) != nil || o.Added != 2*(1-i) {
			t.Fatal(w.Body.String())
		}
	}
	w := req("GET", "/test-secret/api/library", "", false)
	if w.Code != 200 || !strings.Contains(w.Body.String(), "Песня 1") {
		t.Fatal(w.Code, w.Body.String())
	}
	if w = req("GET", "/test-secret/api/audio/1", "", false); w.Code != 200 || w.Body.String() != "remix" {
		t.Fatal(w.Code, w.Body.String())
	}
	if w = req("GET", "/test-secret/api/audio/../library", "", false); w.Code != 404 {
		t.Fatal(w.Code)
	}
	r := httptest.NewRequest(http.MethodGet, "http://evil.example/test-secret/api/library", nil)
	w = httptest.NewRecorder()
	app.ServeHTTP(w, r)
	if w.Code != 403 {
		t.Fatal(w.Code)
	}
}

func TestAudioRangeAndOrigin(t *testing.T) {
	dir := t.TempDir()
	a := newApp(dir, "test-secret", "127.0.0.1:1234")
	path := fixture(t, "a.zip", []string{"0123456789"}, []int{0}, false)
	b, _ := os.ReadFile(path)
	req := func(method, path, body string, headers map[string]string) *httptest.ResponseRecorder {
		r := httptest.NewRequest(method, "http://127.0.0.1:1234/test-secret/"+path, strings.NewReader(body))
		for k, v := range headers {
			r.Header.Set(k, v)
		}
		w := httptest.NewRecorder()
		a.ServeHTTP(w, r)
		return w
	}
	if w := req("POST", "api/import", string(b), map[string]string{"Origin": "https://evil.example", "X-Remix-Request": "1"}); w.Code != 403 {
		t.Fatal(w.Code)
	}
	if w := req("POST", "api/import", string(b), map[string]string{"Origin": "http://127.0.0.1:1234", "X-Remix-Request": "1"}); w.Code != 200 {
		t.Fatal(w.Code, w.Body.String())
	}
	if w := req("GET", "api/audio/0", "", map[string]string{"Range": "bytes=2-5"}); w.Code != 206 || w.Body.String() != "2345" {
		t.Fatal(w.Code, w.Body.String())
	}
	if w := req("GET", "", "", nil); w.Code != 200 || !strings.Contains(w.Header().Get("Content-Security-Policy"), "connect-src 'self'") {
		t.Fatal(w.Code, w.Header())
	}
}
