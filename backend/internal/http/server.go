// Package http is the public API the website talks to.
package http

import (
	"context"
	"log/slog"
	"net/http"

	"github.com/jackc/pgx/v5/pgxpool"

	"github.com/Abhay030405/Talnex-HACKIIITD/backend/internal/auth"
	"github.com/Abhay030405/Talnex-HACKIIITD/backend/internal/candidates"
	"github.com/Abhay030405/Talnex-HACKIIITD/backend/internal/events"
	"github.com/Abhay030405/Talnex-HACKIIITD/backend/internal/jobs"
	"github.com/Abhay030405/Talnex-HACKIIITD/backend/internal/live"
	"github.com/Abhay030405/Talnex-HACKIIITD/backend/internal/projects"
)

type Options struct {
	Pool               *pgxpool.Pool
	WebOrigin          string
	EnableDevEndpoints bool
	Log                *slog.Logger
	// Files keeps uploaded resumes. Nil turns resume upload off.
	Files ResumeFiles
	// ProofLinks makes short-lived screenshot links for the report. Nil leaves the links out.
	ProofLinks ProofLinks
	// FileRemover deletes stored files when a candidate is deleted. Nil skips file deletion.
	FileRemover FileRemover
	// SMSGatewayKey is the secret the team phone sends in X-Gateway-Key. Empty switches phone sign-up off.
	SMSGatewayKey string
	// Ready reports whether the services behind the API are reachable (database, storage).
	Ready func(ctx context.Context) error
	// Walkthrough limits the voice walkthrough questions (recording size, questions per day).
	Walkthrough WalkthroughLimits
	// Tour limits the guided tours (tours per project per day).
	Tour TourLimits
	// Live passes the worker's live events to viewers (docs/live_events.md). Nil turns the live view off.
	Live *live.Hub
}

type server struct {
	opts       Options
	events     *events.Store
	candidates *candidates.Store
	projects   *projects.Store
	queue      *jobs.Queue
	sms        *smsLimiter
}

// NewHandler builds the API routes.
func NewHandler(o Options) http.Handler {
	if o.Log == nil {
		o.Log = slog.Default()
	}
	s := &server{
		opts:       o,
		events:     events.NewStore(o.Pool),
		candidates: candidates.NewStore(o.Pool),
		projects:   projects.NewStore(o.Pool),
		queue:      jobs.NewQueue(o.Pool),
		sms:        &smsLimiter{},
	}

	public := http.NewServeMux()
	public.HandleFunc("GET /healthz", s.healthz)
	public.HandleFunc("GET /readyz", s.readyz)

	private := http.NewServeMux()
	private.HandleFunc("GET /v1/me", s.me)
	private.HandleFunc("POST /v1/events", s.createEvent)
	private.HandleFunc("GET /v1/events", s.listEvents)
	private.HandleFunc("GET /v1/events/{id}", s.getEvent)
	private.HandleFunc("POST /v1/events/{id}/projects", s.createProject)
	private.HandleFunc("GET /v1/events/{id}/projects", s.listProjects)
	private.HandleFunc("POST /v1/events/{id}/run", s.runEvent)
	private.HandleFunc("GET /v1/projects/{id}", s.getProject)
	private.HandleFunc("GET /v1/projects/{id}/proof", s.getProjectProof)
	private.HandleFunc("GET /v1/events/{id}/overview", s.getEventOverview)
	private.HandleFunc("GET /v1/events/{id}/compare", s.getEventCompare)
	private.HandleFunc("PUT /v1/events/{id}/criteria", s.updateCriteria)
	private.HandleFunc("POST /v1/projects/{id}/ask", s.askProject)
	private.HandleFunc("GET /v1/projects/{id}/asks", s.listProjectAsks)
	private.HandleFunc("POST /v1/projects/{id}/run", s.runProject)
	private.HandleFunc("POST /v1/roles", s.createRole)
	private.HandleFunc("GET /v1/roles", s.listRoles)
	private.HandleFunc("GET /v1/roles/{id}", s.getRole)
	private.HandleFunc("PUT /v1/roles/{id}", s.updateRole)
	private.HandleFunc("POST /v1/candidates", s.createCandidate)
	private.HandleFunc("GET /v1/candidates", s.listCandidates)
	private.HandleFunc("GET /v1/candidates/{id}", s.getCandidate)
	private.HandleFunc("POST /v1/candidates/{id}/resume", s.uploadResume)
	private.HandleFunc("GET /v1/candidates/{id}/report", s.getReport)
	private.HandleFunc("GET /v1/candidates/{id}/progress", s.getProgress)
	private.HandleFunc("GET /v1/candidates/{id}/found", s.getFound)
	private.HandleFunc("POST /v1/candidates/{id}/confirm", s.confirmCandidate)
	private.HandleFunc("DELETE /v1/candidates/{id}", s.deleteCandidate)
	private.HandleFunc("POST /v1/candidates/{id}/rerun-coding", s.rerunCoding)
	private.HandleFunc("GET /v1/candidates/{id}/jobs", s.listCandidateJobs)
	private.HandleFunc("POST /v1/candidates/{id}/run-stages", s.runCandidateStages)
	private.HandleFunc("POST /v1/candidate-projects/{id}/run-stages", s.runCandidateProjectStages)
	private.HandleFunc("GET /v1/projects/{id}/jobs", s.listProjectJobs)
	private.HandleFunc("POST /v1/projects/{id}/run-stages", s.runProjectStages)
	private.HandleFunc("POST /v1/jobs/{id}/retry", s.retryJob)
	private.HandleFunc("GET /v1/jobs/{id}/log", s.getJobLog)
	private.HandleFunc("POST /v1/candidates/{id}/ask", s.askCandidate)
	private.HandleFunc("GET /v1/candidates/{id}/asks", s.listCandidateAsks)
	private.HandleFunc("POST /v1/candidate-projects/{id}/rerun", s.rerunCandidateProject)
	private.HandleFunc("POST /v1/candidate-projects/{id}/custom-test", s.customTestCandidateProject)
	private.HandleFunc("GET /v1/candidate-projects/{id}/custom-tests", s.listCandidateProjectCustomTests)
	private.HandleFunc("POST /v1/projects/{id}/custom-test", s.customTestProject)
	private.HandleFunc("GET /v1/projects/{id}/custom-tests", s.listProjectCustomTests)
	private.HandleFunc("POST /v1/projects/{id}/walkthroughs", s.askProjectWalkthrough)
	private.HandleFunc("GET /v1/projects/{id}/walkthroughs", s.listProjectWalkthroughs)
	private.HandleFunc("POST /v1/candidate-projects/{id}/walkthroughs", s.askCandidateProjectWalkthrough)
	private.HandleFunc("GET /v1/candidate-projects/{id}/walkthroughs", s.listCandidateProjectWalkthroughs)
	private.HandleFunc("GET /v1/walkthroughs/{id}", s.getWalkthrough)
	// Guided tour (architecture section 32): a chat beside the live site. Open to everyone, like the rest of TalNex.
	private.HandleFunc("POST /v1/projects/{id}/tours", s.startProjectTour)
	private.HandleFunc("POST /v1/candidate-projects/{id}/tours", s.startCandidateProjectTour)
	private.HandleFunc("POST /v1/tours/{id}/messages", s.askTour)
	private.HandleFunc("GET /v1/tours/{id}", s.getTour)
	// Live view: what TalNex is doing right now on a project, a resume project, a candidate or a whole event.
	private.HandleFunc("GET /v1/live/{kind}/{id}", s.getLive)
	if o.EnableDevEndpoints {
		private.HandleFunc("POST /v1/dev/selftest", s.startSelfTest)
		private.HandleFunc("GET /v1/dev/selftest/{target}", s.selfTestStatus)
	}

	root := http.NewServeMux()
	root.Handle("/healthz", public)
	root.Handle("/readyz", public)
	// Gateway route: the phone is checked by its gateway key.
	root.HandleFunc("POST /v1/sms/incoming", s.incomingSMS)
	if o.EnableDevEndpoints {
		// Local demos only: mission control for everything the worker is doing.
		root.HandleFunc("GET /v1/dev/live", s.getDevLive)
		root.HandleFunc("GET /v1/dev/live/view", s.getDevLiveView)
		root.HandleFunc("GET /v1/dev/live/names", s.getDevLiveNames)
	}
	root.Handle("/", auth.Middleware(o.Pool)(private))

	return recoverer(o.Log)(logger(o.Log)(cors(o.WebOrigin)(root)))
}
