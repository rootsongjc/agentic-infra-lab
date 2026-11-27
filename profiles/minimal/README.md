# profiles/minimal

The default profile and the meetup demo: CPU + 1 GPU, with the inference, execution and
context paths. The GPU carries two LLM replicas (11 GiB each), the image-editing model
(18 GiB) and speech to text (3 GiB). kagent is not included.

Status: defined on paper in [`profile.yaml`](profile.yaml), the ordered list of install steps that `make virtual-test` checks. **Unvalidated on real hardware**; `make deploy` does not exist yet.
