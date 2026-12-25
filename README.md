# go-lint

Go quality gate aligned with `go.md` — combines `go vet`, `golangci-lint` (strict preset in `presets/.golangci.yml`), `govulncheck`, and custom static checks (`GO001–007`: `%w` wrapping, `errors.Is`, `.up.sql`/`.down.sql` pairing, `cmd/` purity, `sqlc`/`pgx` mixing, goroutine context, `httpx.Error`).
