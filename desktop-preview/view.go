package main

import (
	"fmt"
	"strings"
)

const (
	idImport        = 101
	idCancel        = 102
	idSearch        = 103
	idFilter        = 104
	idRoots         = 105
	idVersions      = 106
	idPlay          = 107
	idPause         = 108
	idStop          = 109
	idPrev          = 110
	idNext          = 111
	idSeek          = 112
	idTitle         = 201
	idVersionHeader = 202
	idLyricsHeader  = 203
	idLyrics        = 204
	idNow           = 205
	idStatus        = 206
	idLibraryHeader = 207
	idEmpty         = 208
	idTime          = 209
	idSubtitle      = 210
	idProgress      = 211
	idNoVersions    = 212
	idSearchLabel   = 213
	idImportMeter   = 214
)

type groupRow struct {
	Root, Versions int
	Favorite       bool
}

func browse(s State, query, filter string) []groupRow {
	q := strings.ToLower(strings.TrimSpace(query))
	n := len(s.Tracks)
	groups := make([]groupRow, n)
	matches := make([]bool, n)
	allowed := make([]bool, n)
	if strings.HasPrefix(filter, "playlist:") {
		for _, i := range s.Playlists[strings.TrimPrefix(filter, "playlist:")] {
			if i >= 0 && i < n {
				r := s.Tracks[i].Root
				if r >= 0 && r < n {
					allowed[r] = true
				}
			}
		}
	}
	for _, t := range s.Tracks {
		r := t.Root
		if r < 0 || r >= n {
			continue
		}
		groups[r].Root = r
		groups[r].Versions++
		groups[r].Favorite = groups[r].Favorite || t.Favorite
		matches[r] = matches[r] || strings.Contains(strings.ToLower(t.Title+" "+t.Artist), q)
	}
	out := []groupRow{}
	for i, t := range s.Tracks {
		if i != t.Root || !matches[i] {
			continue
		}
		if filter == "favorites" && !groups[i].Favorite {
			continue
		}
		if strings.HasPrefix(filter, "playlist:") && !allowed[i] {
			continue
		}
		out = append(out, groups[i])
	}
	return out
}

type boxRect struct{ X, Y, W, H int }

func studioLayout(w, h, dpi int) map[int]boxRect {
	if dpi <= 0 {
		dpi = 96
	}
	d := func(v int) int { return (v*dpi + 48) / 96 }
	m := d(20)
	gap := d(12)
	header := d(104)
	footer := d(112)
	bodyTop := header + d(86)
	bodyEnd := h - footer - d(12)
	bodyH := bodyEnd - bodyTop
	left := (w - 2*m - gap) * 51 / 100
	right := w - 2*m - gap - left
	rx := m + left + gap
	versH := bodyH * 40 / 100
	b := map[int]boxRect{}
	put := func(id, x, y, ww, hh int) { b[id] = boxRect{x, y, ww, hh} }
	put(idTitle, m, d(13), w-2*m, d(34))
	put(idSubtitle, m, d(50), w-2*m, d(24))
	put(idImport, m, d(80), d(170), d(38))
	put(idCancel, m+d(178), d(80), d(86), d(38))
	put(idSearchLabel, m+d(276), d(87), d(53), d(24))
	put(idSearch, m+d(334), d(80), w-2*m-d(334), d(38))
	put(idFilter, m, d(128), left, d(30))
	put(idLibraryHeader, m, d(164), left, d(23))
	put(idVersionHeader, rx, d(164), right, d(23))
	put(idRoots, m, bodyTop, left, bodyH)
	put(idEmpty, m, bodyTop, left, bodyH)
	put(idVersions, rx, bodyTop, right, versH)
	put(idNoVersions, rx, bodyTop, right, versH)
	put(idLyricsHeader, rx, bodyTop+versH+d(8), right, d(22))
	put(idLyrics, rx, bodyTop+versH+d(32), right, bodyH-versH-d(32))
	fy := h - footer
	put(idNow, m, fy, w-2*m-d(126), d(23))
	put(idTime, w-m-d(120), fy, d(120), d(23))
	put(idSeek, m, fy+d(27), w-2*m, d(23))
	widths := []int{64, 102, 112, 64, 64}
	ids := []int{idPrev, idPlay, idPause, idStop, idNext}
	x := m
	for i, id := range ids {
		put(id, x, fy+d(54), d(widths[i]), d(35))
		x += d(widths[i] + 7)
	}
	put(idStatus, x, fy+d(54), w-m-x, d(35))
	put(idProgress, rx, d(128), right, d(19))
	put(idImportMeter, rx, d(149), right, d(9))
	return b
}
func clock(ms int64) string {
	if ms < 0 {
		ms = 0
	}
	s := ms / 1000
	if s >= 3600 {
		return fmt.Sprintf("%d:%02d:%02d", s/3600, (s/60)%60, s%60)
	}
	return fmt.Sprintf("%d:%02d", s/60, s%60)
}
func seekMillis(p, d int64) int64 {
	if d <= 0 || p < 0 {
		return 0
	}
	if p >= 1000 {
		return d
	}
	return (d/1000)*p + (d%1000)*p/1000
}
