# Namespaces

[The namespace manifest](manifests/namespaces.yaml) is the first bootstrap step. The Local installer creates namespaces before applying charts and manifests. The release install declares its own `release-demo` namespace in its [manifest](../release-demo/manifests.yaml).
