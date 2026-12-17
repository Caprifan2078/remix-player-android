package main

import (
	"context"
	"os"
	"testing"
	"time"
)

func TestImportedLibraryBrowse(t *testing.T) {
	dir := t.TempDir()
	// On Windows an antivirus scan can briefly hold newly imported audio files,
	// making TempDir's single RemoveAll fail with "directory is not empty".
	t.Cleanup(func() {
		for i := 0; i < 20; i++ {
			if os.RemoveAll(dir) == nil {
				return
			}
			time.Sleep(100 * time.Millisecond)
		}
	})
	names := make([]string, 351)
	roots := make([]int, 351)
	for i := range names {
		names[i] = clock(int64(i) * 1000)
		roots[i] = i / 3 * 3
	}
	p := fixture(t, "library.zip", names, roots, false)
	if _, e := Import(context.Background(), dir, p, nil); e != nil {
		t.Fatal(e)
	}
	s, e := Load(dir)
	if e != nil {
		t.Fatal(e)
	}
	rows := browse(s, "", "all")
	if len(rows) != 117 {
		t.Fatal(len(rows))
	}
	for _, r := range rows {
		if r.Versions != 3 {
			t.Fatal(r)
		}
	}
	if len(browse(s, "Песня 350", "all")) != 1 {
		t.Fatal("search remix")
	}
	if len(browse(s, "Несуществующий трек", "all")) != 0 {
		t.Fatal("empty search")
	}
	if _, e = os.Stat(p); e != nil {
		t.Fatal(e)
	}
}
