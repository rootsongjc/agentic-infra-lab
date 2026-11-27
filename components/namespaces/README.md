# components/namespaces

Not an upstream component: the namespaces the profiles use, as one manifest that is the
first step of every profile. See the header of
[`manifests/namespaces.yaml`](manifests/namespaces.yaml) for why they are created up front
and not by `helm --create-namespace`.

Status: checked by `make virtual-test` (check `namespace`: every namespace a step uses
must be created by an earlier step). Applied once in a throwaway VM during the local
probe, in the form the `local` profile had then. Unvalidated on the cloud target.
