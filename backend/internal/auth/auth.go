// Package auth gives every API request the one shared TalNex account.
//
// TalNex has no sign-in: it is one website for everyone, and anyone can see everyone's work. The database still
// records an owner on events, candidates, roles, questions and tours, so every request runs as one built-in shared
// account. Nobody signs in as it, and no token is needed.
package auth

import (
	"context"
	"net/http"
	"sync"

	"github.com/jackc/pgx/v5/pgxpool"
)

type ctxKey struct{}

// SharedEmail names the one built-in account that owns everything made through the API. It is a fixed label for the
// users row, not anyone's address, and nothing is ever sent to it.
const SharedEmail = "shared@talnex.local"

// Identity is the account a request runs as: always the shared account.
type Identity struct {
	UserID string
	Email  string
}

// Middleware puts the shared account into every request that passes through it.
func Middleware(pool *pgxpool.Pool) func(http.Handler) http.Handler {
	var (
		mu sync.Mutex
		id string
	)
	sharedID := func(ctx context.Context) (string, error) {
		mu.Lock()
		defer mu.Unlock()
		if id != "" {
			return id, nil
		}
		got, err := upsertShared(ctx, pool)
		if err != nil {
			return "", err
		}
		id = got
		return id, nil
	}
	return func(next http.Handler) http.Handler {
		return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			userID, err := sharedID(r.Context())
			if err != nil {
				http.Error(w, `{"error":"could not load the shared account"}`, http.StatusInternalServerError)
				return
			}
			ctx := context.WithValue(r.Context(), ctxKey{}, Identity{UserID: userID, Email: SharedEmail})
			next.ServeHTTP(w, r.WithContext(ctx))
		})
	}
}

// From returns the account a request runs as, for a request that went through Middleware.
func From(ctx context.Context) (Identity, bool) {
	id, ok := ctx.Value(ctxKey{}).(Identity)
	return id, ok
}

// upsertShared finds or creates the shared account and returns its id.
func upsertShared(ctx context.Context, pool *pgxpool.Pool) (string, error) {
	var id string
	err := pool.QueryRow(ctx, `
		INSERT INTO users (email, name) VALUES ($1, 'TalNex')
		ON CONFLICT (email) DO UPDATE SET email = EXCLUDED.email
		RETURNING id::text`, SharedEmail).Scan(&id)
	return id, err
}
