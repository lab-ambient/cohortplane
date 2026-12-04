// Benchmark-only equivalent logistic kernel; not a deployed node runtime.
package main

import (
	"encoding/json"
	"math"
	"os"
	"time"
)

type Input struct {
	X       [][]float64
	Y       []float64
	Epochs  int
	Rate    float64
	Repeats int
}

func train(v Input) ([]float64, float64) {
	w := make([]float64, len(v.X[0]))
	b := 0.0
	for e := 0; e < v.Epochs; e++ {
		g := make([]float64, len(w))
		bg := 0.0
		for j, x := range v.X {
			z := b
			for k, a := range x {
				z += w[k] * a
			}
			p := 0.0
			if z >= 0 {
				p = 1 / (1 + math.Exp(-z))
			} else {
				a := math.Exp(z)
				p = a / (1 + a)
			}
			er := p - v.Y[j]
			bg += er
			for k, a := range x {
				g[k] += er * a
			}
		}
		r := v.Rate / float64(len(v.X))
		for k := range w {
			w[k] = math.Max(-20, math.Min(20, w[k]-r*g[k]))
		}
		b = math.Max(-20, math.Min(20, b-r*bg))
	}
	return w, b
}
func main() {
	var v Input
	if err := json.NewDecoder(os.Stdin).Decode(&v); err != nil {
		panic(err)
	}
	train(v)
	times := []float64{}
	var w []float64
	var b float64
	for i := 0; i < v.Repeats; i++ {
		start := time.Now()
		w, b = train(v)
		times = append(times, float64(time.Since(start).Nanoseconds())/1e6)
	}
	json.NewEncoder(os.Stdout).Encode(map[string]any{"times_ms": times, "weights": w, "intercept": b})
}
