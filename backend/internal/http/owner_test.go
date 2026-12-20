package http_test

import (
	"bytes"
	"encoding/json"
	"io"
	nethttp "net/http"
	"testing"
)

// roleCall sends a request. The email and role are left from the sign-in days and are ignored by the API.
func roleCall(t *testing.T, base, method, path, email, role string, body any) (int, string) {
	t.Helper()
	var rd io.Reader
	if body != nil {
		raw, _ := json.Marshal(body)
		rd = bytes.NewReader(raw)
	}
	req, _ := nethttp.NewRequest(method, base+path, rd)
	if body != nil {
		req.Header.Set("Content-Type", "application/json")
	}
	resp, err := nethttp.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	out, _ := io.ReadAll(resp.Body)
	return resp.StatusCode, string(out)
}

func idOf(t *testing.T, code int, out string) string {
	t.Helper()
	if code != 201 {
		t.Fatalf("create: %d %s", code, out)
	}
	var v struct {
		ID string `json:"id"`
	}
	_ = json.Unmarshal([]byte(out), &v)
	return v.ID
}

// ownerRoutes is every private route in server.go (the dev routes are left out on purpose).
// "scoped" routes name one object of the owner; the others are checked for sign-in, role and not leaking lists.
var ownerRoutes = []struct {
	method, path, role string
	scoped             bool
}{
	{"GET", "/v1/me", "", false},
	{"POST", "/v1/auth/register", "", false},
	{"POST", "/v1/events", "organizer", false},
	{"GET", "/v1/events", "organizer", false},
	{"GET", "/v1/events/{event}", "organizer", true},
	{"POST", "/v1/events/{event}/projects", "organizer", true},
	{"GET", "/v1/events/{event}/projects", "organizer", true},
	{"POST", "/v1/events/{event}/run", "organizer", true},
	{"GET", "/v1/projects/{project}", "organizer", true},
	{"GET", "/v1/projects/{project}/proof", "organizer", true},
	{"GET", "/v1/events/{event}/overview", "organizer", true},
	{"GET", "/v1/events/{event}/compare", "organizer", true},
	{"POST", "/v1/projects/{project}/run", "organizer", true},
	{"PUT", "/v1/events/{event}/criteria", "organizer", true},
	{"POST", "/v1/projects/{project}/ask", "organizer", true},
	{"GET", "/v1/projects/{project}/asks", "organizer", true},
	{"POST", "/v1/roles", "recruiter", false},
	{"GET", "/v1/roles", "recruiter", false},
	{"GET", "/v1/roles/{role}", "recruiter", true},
	{"PUT", "/v1/roles/{role}", "recruiter", true},
	{"POST", "/v1/candidates", "recruiter", false},
	{"GET", "/v1/candidates", "recruiter", false},
	{"GET", "/v1/candidates/{cand}", "recruiter", true},
	{"POST", "/v1/candidates/{cand}/resume", "recruiter", true},
	{"GET", "/v1/candidates/{cand}/report", "recruiter", true},
	{"GET", "/v1/candidates/{cand}/progress", "recruiter", true},
	{"GET", "/v1/candidates/{cand}/found", "recruiter", true},
	{"POST", "/v1/candidates/{cand}/confirm", "recruiter", true},
	{"POST", "/v1/candidates/{cand}/rerun-coding", "recruiter", true},
	{"GET", "/v1/candidates/{cand}/jobs", "recruiter", true},
	{"POST", "/v1/candidates/{cand}/run-stages", "recruiter", true},
	{"POST", "/v1/candidate-projects/{cproj}/run-stages", "recruiter", true},
	{"GET", "/v1/projects/{project}/jobs", "organizer", true},
	{"POST", "/v1/projects/{project}/run-stages", "organizer", true},
	{"POST", "/v1/jobs/{job}/retry", "", true},
	{"GET", "/v1/jobs/{job}/log", "", true},
	{"POST", "/v1/candidates/{cand}/ask", "recruiter", true},
	{"GET", "/v1/candidates/{cand}/asks", "recruiter", true},
	{"POST", "/v1/candidate-projects/{cproj}/rerun", "recruiter", true},
	{"POST", "/v1/candidate-projects/{cproj}/custom-test", "recruiter", true},
	{"GET", "/v1/candidate-projects/{cproj}/custom-tests", "recruiter", true},
	{"POST", "/v1/projects/{project}/custom-test", "organizer", true},
	{"GET", "/v1/projects/{project}/custom-tests", "organizer", true},
	{"DELETE", "/v1/candidates/{cand}", "recruiter", true},
	{"POST", "/v1/projects/{project}/walkthroughs", "organizer", true},
	{"GET", "/v1/projects/{project}/walkthroughs", "organizer", true},
	{"POST", "/v1/candidate-projects/{cproj}/walkthroughs", "recruiter", true},
	{"GET", "/v1/candidate-projects/{cproj}/walkthroughs", "recruiter", true},
	{"GET", "/v1/walkthroughs/{walk}", "", true},
	{"POST", "/v1/projects/{project}/tours", "organizer", true},
	{"POST", "/v1/candidate-projects/{cproj}/tours", "recruiter", true},
	{"POST", "/v1/tours/{tour}/messages", "", true},
	{"GET", "/v1/tours/{tour}", "", true},
	{"GET", "/v1/live/{kind}/{event}", "", true},
}
