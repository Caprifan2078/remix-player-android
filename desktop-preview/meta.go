package main

import (
	"encoding/json"
	"io"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
)

type userMeta struct {
	Favorites        map[string]bool  `json:"favorites,omitempty"`
	Playlists        map[string][]int `json:"playlists,omitempty"`
	DeletedPlaylists []string         `json:"deletedPlaylists,omitempty"`
}

var userMetaMu sync.Mutex

func userMetaFile(dir string) string { return filepath.Join(dir, "user-meta.json") }

func loadUserMeta(dir string) (userMeta, error) {
	m := userMeta{Favorites: map[string]bool{}, Playlists: map[string][]int{}}
	b, e := os.ReadFile(userMetaFile(dir))
	if os.IsNotExist(e) {
		return m, nil
	}
	if e != nil {
		return m, e
	}
	if len(b) == 0 {
		return m, nil
	}
	if e = json.Unmarshal(b, &m); e != nil {
		return userMeta{Favorites: map[string]bool{}, Playlists: map[string][]int{}}, fail("invalid local user data")
	}
	if m.Favorites == nil {
		m.Favorites = map[string]bool{}
	}
	if m.Playlists == nil {
		m.Playlists = map[string][]int{}
	}
	return m, nil
}

func saveUserMeta(dir string, m userMeta) error {
	if e := os.MkdirAll(dir, 0700); e != nil {
		return e
	}
	b, e := json.Marshal(m)
	if e != nil {
		return e
	}
	f, e := os.CreateTemp(dir, "pending-meta-")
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
	return os.Rename(name, userMetaFile(dir))
}

func (a *app) setFavorite(w http.ResponseWriter, r *http.Request, raw string) {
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
	var req struct {
		Favorite *bool `json:"favorite"`
	}
	body := http.MaxBytesReader(w, r.Body, 4096)
	defer body.Close()
	b, e := io.ReadAll(body)
	if e != nil {
		apiError(w, 400, e)
		return
	}
	if e = json.Unmarshal(b, &req); e != nil || req.Favorite == nil {
		apiError(w, 400, fail("invalid favorite request"))
		return
	}
	userMetaMu.Lock()
	defer userMetaMu.Unlock()
	m, e := loadUserMeta(a.dir)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	m.Favorites[strconv.Itoa(i)] = *req.Favorite
	if e = saveUserMeta(a.dir, m); e != nil {
		apiError(w, 500, e)
		return
	}
	jsonReply(w, 200, map[string]any{"ok": true, "favorite": *req.Favorite})
}

func (a *app) playlists(w http.ResponseWriter, r *http.Request) {
	s, e := Load(a.dir)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	var req struct {
		Action string `json:"action"`
		Name   string `json:"name"`
		Root   *int   `json:"root"`
	}
	body := http.MaxBytesReader(w, r.Body, 32<<10)
	defer body.Close()
	b, e := io.ReadAll(body)
	if e != nil {
		apiError(w, 400, e)
		return
	}
	if e = json.Unmarshal(b, &req); e != nil {
		apiError(w, 400, fail("invalid playlist request"))
		return
	}
	name := strings.TrimSpace(req.Name)
	if name == "" || len(name) > 320 {
		apiError(w, 400, fail("invalid playlist name"))
		return
	}
	userMetaMu.Lock()
	defer userMetaMu.Unlock()
	m, e := loadUserMeta(a.dir)
	if e != nil {
		apiError(w, 500, e)
		return
	}
	isDeleted := func(n string) bool {
		for _, d := range m.DeletedPlaylists {
			if d == n {
				return true
			}
		}
		return false
	}
	baseList := func(n string) ([]int, bool) {
		if v, ok := m.Playlists[n]; ok {
			return append([]int{}, v...), true
		}
		if isDeleted(n) {
			return nil, false
		}
		if v, ok := s.Playlists[n]; ok {
			return append([]int{}, v...), true
		}
		return nil, false
	}
	validRoot := func() (int, bool) {
		if req.Root == nil {
			return 0, false
		}
		i := *req.Root
		if i < 0 || i >= len(s.Tracks) || s.Tracks[i].Root != i {
			return 0, false
		}
		return i, true
	}
	switch req.Action {
	case "create":
		if _, ok := baseList(name); ok {
			apiError(w, 409, fail("плейлист уже существует"))
			return
		}
		m.DeletedPlaylists = removeString(m.DeletedPlaylists, name)
		m.Playlists[name] = []int{}
	case "delete":
		delete(m.Playlists, name)
		if _, ok := s.Playlists[name]; ok && !isDeleted(name) {
			m.DeletedPlaylists = append(m.DeletedPlaylists, name)
		}
	case "add":
		root, ok := validRoot()
		if !ok {
			apiError(w, 400, fail("invalid track root"))
			return
		}
		list, exists := baseList(name)
		if !exists {
			apiError(w, 404, fail("плейлист не найден"))
			return
		}
		found := false
		for _, v := range list {
			if v == root {
				found = true
				break
			}
		}
		if !found {
			list = append(list, root)
		}
		m.Playlists[name] = list
	case "remove":
		root, ok := validRoot()
		if !ok {
			apiError(w, 400, fail("invalid track root"))
			return
		}
		list, exists := baseList(name)
		if !exists {
			apiError(w, 404, fail("плейлист не найден"))
			return
		}
		out := list[:0]
		for _, v := range list {
			if v != root {
				out = append(out, v)
			}
		}
		m.Playlists[name] = append([]int{}, out...)
	default:
		apiError(w, 400, fail("unknown playlist action"))
		return
	}
	if e = saveUserMeta(a.dir, m); e != nil {
		apiError(w, 500, e)
		return
	}
	jsonReply(w, 200, map[string]any{"ok": true})
}

func removeString(list []string, s string) []string {
	out := list[:0]
	for _, v := range list {
		if v != s {
			out = append(out, v)
		}
	}
	return out
}

func mergedPlaylists(state map[string][]int, m userMeta) map[string][]int {
	out := map[string][]int{}
	deleted := map[string]bool{}
	for _, d := range m.DeletedPlaylists {
		deleted[d] = true
	}
	for k, v := range state {
		if !deleted[k] {
			out[k] = v
		}
	}
	for k, v := range m.Playlists {
		if v == nil {
			v = []int{}
		}
		out[k] = v
	}
	return out
}
