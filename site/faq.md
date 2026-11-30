# FAQ

## Why these projects?

Each layer gets one project, joined to its neighbours by official integrations, standard
protocols and Helm charts, so that the lab needs no adapters of its own. The lower
layers (Kubernetes, gVisor, Kata Containers, vLLM) are mature. The upper layers, the
harness and the context runtime, were picked because they are representative of their
ecosystem and easy to integrate, not because they are settled. That is no verdict on
the alternatives.

## Does it need a GPU?

Not to try it. The Local option runs on a Mac without an NVIDIA GPU: the small model
runs on llama.cpp, on the Mac itself. The Cloud option is designed around one L40S
48 GB GPU, shared through HAMi. It has not been deployed.

## Is the model really local?

The model that plans and calls the tools is: Qwen3-4B on llama.cpp, a process on the
Mac, reached through Agentgateway. The image model is not. In Local the photo is edited
by an external API. A self-hosted image model, FLUX.2 [klein] 4B, is part of the Cloud
design and has not run.

## What does it cost to run?

Local has no cloud spend. The image step calls a paid API only if you give it
credentials. Without them a stub runs, and the screen says so. Cloud means two rented
servers, one of them with a GPU. It has not been run, so there is no measured figure.

## Is the live demo scripted?

No. The model decides on the tool calls and makes them itself, and the application
checks that a picture was really produced. If the agent leaves out the last step, it is
reminded once, and after that the application runs the step and the screen says so. Two
things are prepared: a sandbox and an agent runtime are started ahead of each job, to
save time, and the blocked upload in Act 3 is a drill that the application starts.

## Why only Act 1 and Act 3?

The design has three acts and a close. Act 2, in which the audience uploads its own
photos, is not built. The close needs memory, which needs PowerContext, which is not
deployed. [The demo](demo.md) says what is real and what is not.

## How long does a photo take?

About 20 seconds from "Start" to the picture: 17.5 to 21 s in eight jobs, measured on an
idle Mac with a synthetic test picture. The larger part of that is the external image
model.

<!-- source: README.md "A stage job took 17.5 to 21 s (eight jobs, median 18.4 s; 2026-11-29, an idle Mac, a synthetic test picture)" -->
<!-- source: apps/demo/README.md "a job takes 17.5 to 21 s with it, against 8 to 12 s with" -->

## What keeps code in a sandbox from reaching the internet?

Two things. The sandbox's only proxy is the gateway, which refuses every destination
that no route allows. And a Kubernetes `NetworkPolicy` rejects whatever does not go
through the proxy. [How it works](how-it-works.md) has the diagram.

## Does it run on Linux, or on an Intel Mac?

The Local option was written for, and run on, one Apple-silicon Mac with OrbStack.
Nothing else has been tried.

## Is it production-ready?

No, and it is not meant to be. It has one replica of everything, no high availability
and no identity provider. It is a lab for seeing how the layers fit together.

Back to [the overview](index.md).
