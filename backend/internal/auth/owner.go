package auth

import (
	"context"

	"github.com/jackc/pgx/v5/pgxpool"
)

// Every function below answers "does this thing exist?". TalNex has no sign-in, so every caller may see
// everything; the user id is kept in the signatures only so the callers stay the same.

func OwnsEvent(ctx context.Context, pool *pgxpool.Pool, _, eventID string) (bool, error) {
	return exists(ctx, pool, `SELECT EXISTS (SELECT 1 FROM events WHERE id = $1::uuid)`, eventID)
}

func OwnsProject(ctx context.Context, pool *pgxpool.Pool, _, projectID string) (bool, error) {
	return exists(ctx, pool, `SELECT EXISTS (SELECT 1 FROM projects WHERE id = $1::uuid)`, projectID)
}

func OwnsCandidate(ctx context.Context, pool *pgxpool.Pool, _, candidateID string) (bool, error) {
	return exists(ctx, pool, `SELECT EXISTS (SELECT 1 FROM candidates WHERE id = $1::uuid)`, candidateID)
}

func OwnsCandidateProject(ctx context.Context, pool *pgxpool.Pool, _, candidateProjectID string) (bool, error) {
	return exists(ctx, pool, `SELECT EXISTS (SELECT 1 FROM candidate_projects WHERE id = $1::uuid)`, candidateProjectID)
}

func exists(ctx context.Context, pool *pgxpool.Pool, query string, args ...any) (bool, error) {
	var ok bool
	if err := pool.QueryRow(ctx, query, args...).Scan(&ok); err != nil {
		// A badly formed id is "not found", not a server error.
		if isInvalidUUID(err) {
			return false, nil
		}
		return false, err
	}
	return ok, nil
}
