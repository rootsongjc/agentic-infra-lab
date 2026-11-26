# profiles

A profile selects which components are deployed. Choose one with
`make <target> PROFILE=<name>`; the default is `minimal`.

| Profile | Hardware | Contents |
| --- | --- | --- |
| [external-api/](external-api/) | CPU only, no GPU | No local inference; the model is an external API |
| [minimal/](minimal/) | CPU + 1 GPU | Default meetup demo |
| [full/](full/) | CPU + 1 GPU | `minimal` plus kagent and all experiments |

Status: planned. The profiles are not defined in code yet.
