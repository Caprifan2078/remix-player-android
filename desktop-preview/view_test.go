package main

import "testing"

func TestBrowseRemixAndPlaylist(t *testing.T) {
	s := State{Tracks: []Track{{Title: "Original", Artist: "Artist", Root: 0}, {Title: "Nightcore remix", Root: 0, Favorite: true}, {Title: "Other", Root: 2}}, Playlists: map[string][]int{"Mix": {1}}}
	for _, tc := range []struct {
		query, filter string
		want          int
	}{{"nightcore", "all", 1}, {"artist", "favorites", 1}, {"", "playlist:Mix", 1}, {"other", "playlist:Mix", 0}, {"  ARTIST  ", "all", 1}} {
		a := browse(s, tc.query, tc.filter)
		if len(a) != tc.want {
			t.Fatalf("%+v: %v", tc, a)
		}
		if tc.want == 1 && a[0].Root != 0 {
			t.Fatal(a)
		}
	}
	a := browse(s, "", "all")
	if len(a) != 2 || a[0].Versions != 2 || !a[0].Favorite {
		t.Fatal(a)
	}
}
func TestLayoutFits(t *testing.T) {
	for _, dpi := range []int{96, 120, 144, 192} {
		for _, sz := range [][2]int{{680, 440}, {760, 520}, {980, 650}, {1440, 900}, {1920, 1080}} {
			w, h := sz[0]*dpi/96, sz[1]*dpi/96
			boxes := studioLayout(w, h, dpi)
			for id, r := range boxes {
				if r.X < 0 || r.Y < 0 || r.W < 1 || r.H < 1 || r.X+r.W > w || r.Y+r.H > h {
					t.Fatalf("dpi %d size %v id %d: %+v", dpi, sz, id, r)
				}
			}
			for a, ra := range boxes {
				for b, rb := range boxes {
					if a >= b || a == idEmpty || b == idEmpty || a == idNoVersions || b == idNoVersions {
						continue
					}
					if ra.X < rb.X+rb.W && rb.X < ra.X+ra.W && ra.Y < rb.Y+rb.H && rb.Y < ra.Y+ra.H {
						t.Fatalf("overlap %d %d: %+v %+v", a, b, ra, rb)
					}
				}
			}
		}
	}
}
func TestClockAndSeek(t *testing.T) {
	if clock(-1) != "0:00" || clock(65000) != "1:05" || clock(3660000) != "1:01:00" {
		t.Fatal("clock")
	}
	for _, x := range []struct{ p, d, w int64 }{{500, 123456, 61728}, {1000, 123456, 123456}, {-1, 123456, 0}, {1234, 123456, 123456}, {500, 0, 0}} {
		if seekMillis(x.p, x.d) != x.w {
			t.Fatal(x)
		}
	}
}
