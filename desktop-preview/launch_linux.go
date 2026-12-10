package main

import (
	"fmt"
	"os"
	"os/exec"
)

func launch(url string) error { return exec.Command("xdg-open", url).Start() }
func fatal(e error)           { fmt.Fprintln(os.Stderr, e) }
