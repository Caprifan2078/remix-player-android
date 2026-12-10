package main

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"flag"
	"fmt"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"time"
)

func main() {
	base, e := os.UserConfigDir()
	if e != nil {
		fatal(e)
		return
	}
	dir := flag.String("store", filepath.Join(base, "RemixPlayerImportPreview"), "library directory")
	noLaunch := flag.Bool("no-launch", false, "do not launch browser (QA)")
	flag.Parse()
	l, e := net.Listen("tcp4", "127.0.0.1:0")
	if e != nil {
		fatal(e)
		return
	}
	var secret [24]byte
	if _, e = rand.Read(secret[:]); e != nil {
		fatal(e)
		return
	}
	a := newApp(*dir, hex.EncodeToString(secret[:]), l.Addr().String())
	srv := &http.Server{Handler: a, ReadHeaderTimeout: 10 * time.Second, IdleTimeout: 30 * time.Second, MaxHeaderBytes: 32768}
	a.shutdown = func() {
		ctx, c := context.WithTimeout(context.Background(), 3*time.Second)
		defer c()
		srv.Shutdown(ctx)
	}
	url := "http://" + a.host + "/" + a.token + "/"
	fmt.Println(url)
	if !*noLaunch {
		if e = launch(url); e != nil {
			fatal(e)
			return
		}
		go func() {
			for range time.NewTicker(30 * time.Second).C {
				a.mu.Lock()
				busy := a.busy
				a.mu.Unlock()
				if !busy && time.Now().Unix()-a.last.Load() > 300 {
					a.shutdown()
					return
				}
			}
		}()
	}
	if e = srv.Serve(l); e != nil && e != http.ErrServerClosed {
		fatal(e)
	}
}
