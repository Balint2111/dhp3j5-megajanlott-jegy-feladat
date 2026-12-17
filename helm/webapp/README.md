# DHP3J5HW Helm chart

A chart három Deploymentet, két Service-t, két ConfigMapet és egy HPA-t telepít. A release neve `webapp`, a tesztelt namespace `dhp3j5`. A parancsokat a repository gyökeréből futtatom.

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace dhp3j5
./deploy.sh
helm status webapp -n dhp3j5
helm get values webapp -n dhp3j5
```

Az alapbeállítás a privát GHCR-image-et és a `dhp3j5` namespace-ben létrehozott `ghcr-pull` Secretet használja. A backend és a generátor image-tárhelye és tagje közös. A `values.yaml`-ból állítható a három Deployment replikaszáma és erőforrásigénye, a két Service portja, a HPA célja és határai, valamint a generátor terhelése. A backend `python.replicas` értéke a kezdeti példányszám, a futó release frissítése az aktuális példányszámból indul ki. A `./deploy.sh` frissítéskor az aktuális `values.yaml` értékeit és a parancsban megadott felülbírálásokat használja.

A helyi k3d próbán a `dhp3j5-python:2.0` image-et előre betöltöttem. A telepítést és a terhelés módosítását így lehet megismételni, a helyi kubeconfig használatával:

```bash
./deploy.sh deploy -f values-local.yaml --set-string python.image.tag=2.0 --wait
./deploy.sh deploy -f values-local.yaml --set-string python.image.tag=2.0 \
  --set loadGenerator.config.requestInterval=20 --wait
kubectl -n dhp3j5 logs deployment/python-load-generator --tail=10
```

Ha a meglévő, kézzel alkalmazott manifeszteket adom át a Helmnek, az első telepítésnél `--take-ownership` kapcsolót adok meg. A helyi Helm 4 próbán a két ConfigMap mezőütközését az egyszeri `--force-conflicts` kapcsoló oldotta fel.

A Helm upgrade a ConfigMap tartalmából számolt ellenőrzőösszeggel indít rolloutot az Nginxnél és a generátornál. A HTML-t a `files/index.html` tartalmazza. Eltávolításkor a release erőforrásai törlődnek, a namespace és a külön létrehozott image pull Secret megmarad.

```bash
./deploy.sh uninstall --wait
```
