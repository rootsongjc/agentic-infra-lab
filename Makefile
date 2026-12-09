# Agentic Infra Lab - command interface.
# `help` and `virtual-test` work for everything. With PROFILE=local, `provision`,
# `bootstrap`, `deploy`, `verify` and `destroy` are implemented (hack/local/): one K3s node
# in an OrbStack machine on a Mac. For the other profiles those targets are stubs that
# report "not implemented" and exit non-zero, except `deploy-kagent`, the last step of
# `deploy` for the full profile.

PROFILE ?= minimal
PROFILES := external-api minimal full local
# Container runtime of sandbox pods. Empty means the profile's default (the first entry of
# `sandbox_runtimes` in its profile.yaml: gvisor). kata is an opt-in and needs KVM. See docs/sandbox-options.md.
SANDBOX_RUNTIME ?=
SANDBOX_RUNTIMES := gvisor kata runc
# Distributed tracing (Jaeger). Empty means the profile's default: on in the Cloud profiles,
# off in the local profile (owner decision 2026-11-27: memory is tight on the Mac Mini;
# TRACING=on switches it on there). TRACING=off is accepted for PROFILE=local only.
# See docs/deployment-options.md.
TRACING ?=
TRACING_MODES := on off
STUB_TARGETS := provision bootstrap deploy verify demo benchmark destroy
# With PROFILE=local a target runs hack/local/<target>.sh when that script exists.

# The documentation site (MkDocs): website/README.md. Everything it needs is installed
# into a virtualenv under the git-ignored .out/. A build is "public" unless
# DOCS_AUDIENCE=internal: the public site is the short pages under site/ (mkdocs.yml,
# website/public.yml applied); the internal edition is every document of the repository
# (mkdocs.internal.yml) and is never published.
DOCS_VENV := .out/docs-venv
DOCS_AUDIENCE ?= public
DOCS_ADDR ?= $(if $(filter internal,$(DOCS_AUDIENCE)),127.0.0.1:8000,0.0.0.0:8000)
DOCS_ENV := DOCS_AUDIENCE=$(DOCS_AUDIENCE) NO_MKDOCS_2_WARNING=1
DOCS_CONFIG := $(if $(filter internal,$(DOCS_AUDIENCE)),mkdocs.internal.yml,mkdocs.yml)
DIAGRAMS_ARGS ?=

.DEFAULT_GOAL := help
.PHONY: help virtual-test deploy-kagent docs docs-serve docs-i18n docs-publish diagrams diagrams-check $(STUB_TARGETS)

help:
	@echo "Agentic Infra Lab (implemented: virtual-test; docs; PROFILE=local provision to destroy; deploy-kagent)"
	@echo ""
	@echo "Usage: make <target> [PROFILE=<profile>] [SANDBOX_RUNTIME=<runtime>] [TRACING=on|off]"
	@echo ""
	@echo "Targets:"
	@echo "  help         Show this help (default)"
	@echo "  virtual-test Offline compatibility check of versions.yaml: fetch charts, render,"
	@echo "               validate schemas, CRD versions and image tags. No cluster, no"
	@echo "               credentials. Proves nothing about GPU, KVM or runtime behaviour."
	@echo "               Options: VIRTUAL_TEST_ARGS='--profile minimal --skip-images'"
	@echo "  docs         Build the documentation site into .out/site, strictly (any warning"
	@echo "               fails). Public build by default: the short pages under site/."
	@echo "               DOCS_AUDIENCE=internal builds every document of the repository,"
	@echo "               for reading on this machine. See website/README.md."
	@echo "  docs-serve   Listen on $(DOCS_ADDR) and rebuild on change (override with DOCS_ADDR)"
	@echo "  docs-i18n    Which pages have a Chinese translation, and which translations are"
	@echo "               behind their English source (a warning, not a failure)"
	@echo "  docs-publish PUBLISHES. Builds the public site from main (not from the working"
	@echo "               tree), searches it, uploads it to Cloudflare Pages with this"
	@echo "               machine's wrangler login, and searches the live site."
	@echo "  diagrams     Re-export the draw.io diagrams that changed (docs/assets/diagrams/*.drawio"
	@echo "               to .svg). Needs draw.io desktop; DIAGRAMS_ARGS=--force re-exports all."
	@echo "  diagrams-check  Every diagram has an up-to-date export. Needs no draw.io; CI runs it."
	@echo "  provision    Create the Vultr servers (local: the OrbStack machine) [local only]"
	@echo "  bootstrap    Install Kubernetes, the sandbox runtime and HAMi (local: K3s, gVisor, the model server) [local only]"
	@echo "  deploy       Deploy the components of the profile         [local only]"
	@echo "  deploy-kagent  The last step of deploy for PROFILE=full: install Agent Substrate and"
	@echo "               kagent with the kagent CLI, against the current kubeconfig context."
	@echo "               CHANGES THE CLUSTER. Run once in a local probe; unvalidated on the"
	@echo "               cloud target. See hack/deploy-kagent.sh."
	@echo "  verify       Check that every layer is healthy            [local only]"
	@echo "  demo         Check the stack and open the demo's entry on this machine [local only]"
	@echo "  benchmark    Run the experiments and collect metrics      [not implemented]"
	@echo "  destroy      Tear everything down                         [local only]"
	@echo ""
	@echo "Profiles: $(PROFILES)"
	@echo "Sandbox runtimes: $(SANDBOX_RUNTIMES) (default: gvisor)"
	@echo "Tracing: $(TRACING_MODES) (default: on, except PROFILE=local: off; off is accepted for local only)"
	@echo "Current PROFILE: $(PROFILE)"

# Runs for every profile and every sandbox runtime, and for the local profile with tracing
# off, unless VIRTUAL_TEST_ARGS narrows the profiles. PROFILE, SANDBOX_RUNTIME and TRACING
# are not used.
virtual-test:
	@./hack/virtual-test.sh $(VIRTUAL_TEST_ARGS)

$(DOCS_VENV)/.installed: website/requirements.txt
	@python3 -m venv $(DOCS_VENV)
	@$(DOCS_VENV)/bin/python -m pip install --quiet --disable-pip-version-check --require-hashes -r website/requirements.txt
	@touch $@

docs: $(DOCS_VENV)/.installed
	@./website/fetch-mermaid.sh
	@$(DOCS_ENV) $(DOCS_VENV)/bin/mkdocs build --strict -f $(DOCS_CONFIG)

docs-serve: $(DOCS_VENV)/.installed
	@./website/fetch-mermaid.sh
	@$(DOCS_ENV) $(DOCS_VENV)/bin/mkdocs serve -f $(DOCS_CONFIG) --dev-addr $(DOCS_ADDR)

docs-i18n:
	@python3 website/i18n_status.py

docs-publish:
	@./website/publish.sh

# The diagrams of the documents: draw.io sources and their committed SVG exports
# (docs/assets/diagrams, hack/diagrams.py, website/README.md "Diagrams").
diagrams:
	@python3 hack/diagrams.py export $(DIAGRAMS_ARGS)

diagrams-check:
	@python3 hack/diagrams.py check

# The only implemented part of `deploy`: its last step for the full profile. It installs
# into whatever cluster the current kubeconfig context points at.
deploy-kagent:
	@if [ "$(PROFILE)" != "full" ]; then \
	  echo "error: deploy-kagent belongs to PROFILE=full (kagent and Agent Substrate are in no other profile)" >&2; exit 2; fi
	@./hack/deploy-kagent.sh

$(STUB_TARGETS):
	@case " $(PROFILES) " in \
	  *" $(PROFILE) "*) ;; \
	  *) echo "error: unknown PROFILE '$(PROFILE)' (expected one of: $(PROFILES))" >&2; exit 2 ;; \
	esac
	@case " $(SANDBOX_RUNTIMES) " in \
	  *" $(SANDBOX_RUNTIME) "*) ;; \
	  *) [ -z "$(SANDBOX_RUNTIME)" ] || { echo "error: unknown SANDBOX_RUNTIME '$(SANDBOX_RUNTIME)' (expected one of: $(SANDBOX_RUNTIMES))" >&2; exit 2; } ;; \
	esac
	@case " $(TRACING_MODES) " in \
	  *" $(TRACING) "*) ;; \
	  *) [ -z "$(TRACING)" ] || { echo "error: unknown TRACING '$(TRACING)' (expected one of: $(TRACING_MODES))" >&2; exit 2; } ;; \
	esac
	@if [ "$(TRACING)" = "off" ] && [ "$(PROFILE)" != "local" ]; then \
	  echo "error: TRACING=off is only available with PROFILE=local" >&2; exit 2; fi
	@if [ "$(PROFILE)" = "local" ] && [ -x "hack/local/$@.sh" ]; then \
	  SANDBOX_RUNTIME="$(SANDBOX_RUNTIME)" TRACING="$(TRACING)" ./hack/local/$@.sh; \
	else \
	  echo "error: 'make $@' (PROFILE=$(PROFILE)) is not implemented yet; nothing was done." >&2; exit 1; \
	fi
