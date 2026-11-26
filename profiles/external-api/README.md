# profiles/external-api

CPU only, no GPU. The model is served by an external API instead of the local
inference path, so HAMi, vLLM and llm-d are not deployed. Meant for trying the agent
execution and context paths without renting a GPU.

Status: defined on paper in [`profile.yaml`](profile.yaml), the ordered list of install steps that `make virtual-test` checks. **Unvalidated on real hardware**; `make deploy` does not exist yet.
