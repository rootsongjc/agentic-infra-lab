---
description: >-
  Set up Agentic Infra Lab on an Apple silicon Mac with OrbStack and run the photo editing and rollout troubleshooting demos.
---

# Try it yourself

Use an Apple silicon Mac with OrbStack running, Helm, Python 3 with PyYAML, and curl. The first setup needs network access and disk space for the pinned downloads, model and images.

## Start the local stack

From the repository root:

```sh
make provision PROFILE=local
make bootstrap PROFILE=local
make deploy PROFILE=local
make verify PROFILE=local
make demo PROFILE=local
```

`verify` checks the stack and submits a sample photo job. Keep `make demo` running, then open the catalog URL it prints. The default loopback address is `http://127.0.0.1:8088/`. The catalog entry gives its visitors control of the demos, including repair confirmation.

To enable Jaeger, add `TRACING=on` to both `deploy` and `verify`.

<!-- source: docs/local.md "The default is `http://127.0.0.1:8088/`." -->

## Install the rollout demo

After the stack is deployed, run this from the repository root and refresh the catalog:

```sh
hack/local/release-demo.sh deploy
```

Open **Kubernetes rollout troubleshooting**. Diagnosis and approved repair act on the checkout Deployment created by the script. Follow the [demo steps](demo.md#kubernetes-rollout-troubleshooting) to verify the rollout. The base stack's `verify` command runs the photo job and checks Pod readiness. After installing the release demo, repair the checkout fault before running `verify` again.

## Choose an image backend

The photo demo works without provider credentials and labels its placeholder result. For real photo editing, set the provider credentials in the ignored `.env.local` file at the repository root and deploy again. The photo is sent to that provider. Demo jobs and the sample submitted by `make verify` can incur charges.

## Preview without a cluster

From the repository root, with the Python dependencies installed in your active environment:

```sh
cd apps/demo
python -m pip install -r requirements-test.txt uvicorn websockets
python -m ail_demo.simulate
```

Open the URL the simulator prints. The photo workflow is scripted and uses a placeholder. The release page provides a read-only topology preview.

## Clean up

Stop the browser entry with **Ctrl+C**. Run `make destroy PROFILE=local` to delete the lab VM and stop the model server. Downloads stay cached by default.
