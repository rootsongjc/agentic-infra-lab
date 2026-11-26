# Agentic Infra Lab - command interface (early scaffold).
# Every target except `help` is a stub: it reports that it is not implemented
# and exits non-zero. Nothing here deploys anything yet.

PROFILE ?= minimal
PROFILES := external-api minimal full
STUB_TARGETS := provision bootstrap deploy verify demo benchmark destroy

.DEFAULT_GOAL := help
.PHONY: help $(STUB_TARGETS)

help:
	@echo "Agentic Infra Lab (early scaffold: no target is implemented yet)"
	@echo ""
	@echo "Usage: make <target> [PROFILE=<profile>]"
	@echo ""
	@echo "Targets:"
	@echo "  help        Show this help (default)"
	@echo "  provision   Create the Vultr servers                     [not implemented]"
	@echo "  bootstrap   Install Kubernetes, Kata Containers and HAMi [not implemented]"
	@echo "  deploy      Deploy the components of the profile         [not implemented]"
	@echo "  verify      Check that every layer is healthy            [not implemented]"
	@echo "  demo        Run the representative agent task            [not implemented]"
	@echo "  benchmark   Run the experiments and collect metrics      [not implemented]"
	@echo "  destroy     Tear everything down                         [not implemented]"
	@echo ""
	@echo "Profiles: $(PROFILES)"
	@echo "Current PROFILE: $(PROFILE)"

$(STUB_TARGETS):
	@case " $(PROFILES) " in \
	  *" $(PROFILE) "*) ;; \
	  *) echo "error: unknown PROFILE '$(PROFILE)' (expected one of: $(PROFILES))" >&2; exit 2 ;; \
	esac
	@echo "error: 'make $@' (PROFILE=$(PROFILE)) is not implemented yet; nothing was done." >&2
	@exit 1
