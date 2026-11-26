# components/powercontext

[PowerContext](https://github.com/oceanbase/powercontext) is the Context Runtime: a
single instance that the harness accesses directly. Its database configuration also
belongs here: embedded [seekdb](https://github.com/oceanbase/seekdb) is preferred, with
[OceanBase](https://github.com/oceanbase/oceanbase) as the alternative.

Status: configuration on paper. `manifests/powercontext.yaml` (single replica with embedded seekdb; the upstream Helm chart supports external OceanBase only, and the image has to be built from the pinned tag). It is rendered and schema-checked by `make virtual-test` and is **unvalidated on real hardware**; nothing has been deployed. See [`../../docs/design.md`](../../docs/design.md).
