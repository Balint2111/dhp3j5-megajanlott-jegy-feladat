# Konténeralapú felhőplatformok – megajánlott jegy

Kérészy Bálint László (DHP3J5)

## 1. Az alkalmazás áttekintése

A beadandó egy Nginx frontendből, egy Python backendből és egy terhelésgenerátorból áll. Az Nginx kiszolgálja a nyitóoldalt, és továbbítja az API-kéréseket. A backend Flask alkalmazásként fut Gunicorn mögött. A `/api/message` üzenetet, a `/api/info` Pod-hostnevet és verziót ad vissza. A `/api/compute` prímszámokat keres a megadott ideig, legfeljebb 15 másodpercig. A `/health` végpontot az állapotellenőrző próbák használják.

A repó gyökerében van a [Python alkalmazás](python-app/), az [Nginx konfiguráció](nginx/), a [Kubernetes-manifesztkészlet](k8s/), a [Helm chart](helm/webapp/), a [telepítőszkript](deploy.sh) és a [mérési naplók](evidence/).

## 2. Architektúra

```mermaid
flowchart LR
    Browser["Böngésző"] --> NodePort["nginx-frontend · NodePort 30053"]
    NodePort --> Nginx["Nginx · 1 Pod"]
    Nginx --> Service["python-backend · ClusterIP 18080"]
    Generator["python-load-generator · 1 Pod"] --> Service
    Service --> Python["python-backend · 2–5 Pod, 5000-es port"]
    HPA["python-hpa · 50% átlagos CPU"] -. "replikaszám" .-> Python
```

Minden erőforrás a `dhp3j5` namespace-ben fut. Az Nginx és a generátor a `http://python-backend:18080` Service-címet használja. Az Nginx egy ConfigMapből kapja a HTML-t és a proxybeállítást. A backend és a terhelésgenerátor image-e közös, a módot az `APP_MODE` változó választja ki.

## 3. A Docker image elkészítése

A [Dockerfile](python-app/Dockerfile) a hivatalos `python:3.12-slim` alapimage-et használja. Az egyetemi klaszterhez a `ghcr.io/balint2111/dhp3j5-python:1.0` image-et építettem meg `linux/amd64` platformra és feltöltöttem a GitHub Container Registrybe. A jelenlegi forrás a helyi próbán használt `2.0` változat.

Apple Silicon Macen a jelenlegi image-et így lehet építeni és betölteni a helyi klaszterbe:

```bash
docker build --platform linux/arm64 -t dhp3j5-python:2.0 ./python-app
k3d image import dhp3j5-python:2.0 --cluster dhp3j5-local
```

## 4. Kubernetes-telepítés YAML-okkal

Az eredeti manifesztek a [`k8s/`](k8s/) mappában vannak. Ezek a privát GHCR-image-et használják. A telepítés előtt a `dhp3j5` namespace-ben létre kell hozni a `ghcr-pull` nevű image pull Secretet GHCR-olvasási hozzáféréssel.

```bash
kubectl -n dhp3j5 apply -f k8s/
kubectl -n dhp3j5 get deployments,pods,services,hpa
```

Az egyetemi klaszteren a Podok `Insufficient cpu` ütemezési eseményt kaptak. A futtatási próbákat ezért egy egynode-os k3d klaszteren végeztem el a Macen, szintén a `dhp3j5` namespace-ben. A helyi klaszter indításakor a `127.0.0.1:30053` portot a node `30053`-as portjára kötöttem. A [Kustomize-beállítás](kustomization.yaml) a mérésekhez használt `1.0-local` image-re és kis terhelésre állítja át a YAML-okat. Ha a mostani `2.0` forrással akarom megismételni a YAML-os telepítést, a patch image-értékét `dhp3j5-python:2.0`-ra állítom a betöltés után.

```bash
kubectl --context k3d-dhp3j5-local -n dhp3j5 apply -k .
curl -fsS http://127.0.0.1:30053/health
```

## 5. Terhelésgenerálás

A generátor minden kötegben párhuzamos `/api/compute` kéréseket küld, megvárja a válaszokat, majd kivárja a szünetet. Az értékeket a `load-generator-config` ConfigMap adja át környezeti változóként.

| Változó | Szerep | Alapérték |
| --- | --- | --- |
| `BACKEND_URL` | A Python Service címe | `http://python-backend:18080` |
| `REQUEST_INTERVAL` | Szünet a kötegek között másodpercben | 1 |
| `COMPUTE_DURATION` | Egy számítás időtartama másodpercben | 5 |
| `CONCURRENT_REQUESTS` | Egy köteg párhuzamos kéréseinek száma | 3 |

A mérések között átírtam a ConfigMap értékeit, és a `kubectl -n dhp3j5 rollout restart deployment/python-load-generator` paranccsal újraindítottam a generátort. Az új Pod naplójában ellenőriztem a beállítást és a HTTP-válaszokat.

## 6. Erőforrás-kezelés

| Konténer | CPU request / limit | Memória request / limit |
| --- | --- | --- |
| Python backend | 100m / 500m | 128Mi / 256Mi |
| Nginx | 50m / 250m | 64Mi / 128Mi |
| Terhelésgenerátor | 50m / 200m | 64Mi / 128Mi |

Az ütemező a request alapján foglal helyet. A CPU-limit elérésénél a konténer futását a rendszer lassítja. A memórialimit túllépésekor a rendszer leállíthatja a folyamatot, a konténer pedig `OOMKilled` állapotba kerülhet. A CPU request a HPA számításának alapja is: a backendnél a 100m request 50%-a átlagosan 50m Podonként. Nagy terhelésnél a számítást végző backend használta a legtöbb CPU-t. Ezt a `kubectl top pods -n dhp3j5` kimenetében ellenőriztem.

## 7. HPA

A [`python-hpa.yaml`](k8s/python-hpa.yaml) 2–5 backend replikát és 50%-os átlagos CPU-célt állít be.

| Mérés | Szünet / számítás / párhuzamos kérések | HPA által mért CPU | Kész backend |
| --- | --- | --- | --- |
| [Kis terhelés](evidence/local-hpa-low.txt) | 15 s / 1 s / 1 | 3% | 2/2 |
| [Közepes terhelés](evidence/local-hpa-medium.txt) | 5 s / 2 s / 1 | 62% | 4/4 |
| [Nagy terhelés](evidence/local-hpa-high.txt) | 1 s / 10 s / 10 | 338% | 5/5 |
| [Visszaállás kis terhelésre](evidence/local-hpa-back-to-two.txt) | 15 s / 1 s / 1 | 22% | 2/2 |

Nagy terhelésnél a backend Podok CPU-használata a külön `top` mintában 359–470m között volt. A HPA [fel-](evidence/local-hpa-scale-up.txt) és [visszaskálázási](evidence/local-hpa-scale-down.txt) naplójában, illetve az [eseményekben](evidence/local-hpa-events.txt) látszik a 2 → 3 → 4 → 5 → 2 változás. A terhelés csökkentése után egy ideig még öt replika futott a stabilizációs ablak miatt.

## 8. Helyreállítás

A [backend próbán](evidence/local-backend-recovery.txt) töröltem az egyik Podot, miközben az Nginxen keresztül ismételtem az `/api/info` kérést. A másik Pod válaszolt, majd az új Pod hostneve is megjelent. Az [Nginx próbán](evidence/local-nginx-recovery.txt) a törlés után egy kérés kiesett. A következő mintánál már HTTP 200 érkezett, és az új Nginx Pod futott. A vezérlők szerepét a [README.txt](README.txt) foglalja össze.

## 9. Helm

A `DHP3J5HW` chart a [`helm/webapp/`](helm/webapp/) mappában van, a release neve `webapp`. A `./deploy.sh` telepít vagy frissít a `dhp3j5` namespace-ben, majd kiírja a release állapotát. A namespace a kiírás 10.3. pontjában megadott Neptun-kódot követi.

```bash
helm lint ./helm/webapp
helm template webapp ./helm/webapp --namespace dhp3j5
./deploy.sh
helm list -n dhp3j5
helm status webapp -n dhp3j5
helm get values webapp -n dhp3j5
helm uninstall webapp -n dhp3j5
```

A helyi image-hez a [chart útmutatójában](helm/webapp/README.md) szereplő értékeket használtam. Az egyik upgrade a kötegszünetet 15-ről 20 másodpercre változtatta, amit a [generátor naplója](evidence/local-helm-upgrade-generator.txt) igazol. A kiírás 9.5 E pontját külön is lefuttattam. A chart helyi másolatában a `helm/webapp/values.yaml`-ban 20-ról 12 másodpercre állítottam az intervallumot, majd argumentum nélkül futtattam a `./deploy.sh`-t. A [naplóban](evidence/local-helm-values-upgrade.txt) megjelent az új Helm-revízió, az `interval=12.0s` beállítás és a `HTTP 200` válasz.

Az [uninstall](evidence/local-helm-uninstall.txt) után a Deploymentek, a Service-ek, a HPA és a két alkalmazás-ConfigMap eltűnt. A `dhp3j5` namespace megmaradt. Az [újratelepítés](evidence/local-helm-reinstall.txt) után a NodePorton a `/health` és a `2.0`-s API is válaszolt.

## 10. Teszteredmények

| A kiírás 10.1. pontjának próbája | Eredmény és bizonyíték |
| --- | --- |
| 1. Nginx frontend | A NodePorton betöltődött a [főoldal](evidence/local-nginx-homepage.html). |
| 2. `/api/message` | A Python backend [JSON-üzenetet](evidence/local-api.txt) adott vissza. |
| 3. `/api/info` | Két különböző [Pod-hostnév](evidence/local-backend-hostnames.txt) jelent meg. |
| 4. `/api/compute` | Az egymásodperces [számítás](evidence/local-api.txt) eredményt és futási időt adott vissza. |
| 5. Backend replikák | Kis terhelésnél [két backend Pod](evidence/local-hpa-low.txt) volt elérhető. |
| 6. Erőforrásmérés | A Podok [CPU- és memóriaadatai](evidence/local-hpa-high.txt), valamint a node [metrikái](evidence/local-helm-values-upgrade.txt) elérhetők voltak. |
| 7. Terhelés növelése | A HPA CPU-értéke [3%-ról](evidence/local-hpa-low.txt) [62%-ra](evidence/local-hpa-medium.txt), majd [338%-ra](evidence/local-hpa-high.txt) nőtt. |
| 8. HPA felskálázás | A backend [öt replikáig skálázódott](evidence/local-hpa-scale-up.txt). |
| 9. HPA visszaskálázás | A kis terhelés visszaállítása után ismét [két replika](evidence/local-hpa-back-to-two.txt) futott. |
| 10. Backend Pod törlése | Új Pod jött létre, miközben az [API tovább válaszolt](evidence/local-backend-recovery.txt). |
| 11. Nginx Pod törlése | Az [új Nginx Pod](evidence/local-nginx-recovery.txt) elindult, a főoldal ismét HTTP 200-at adott. |
| 12. ConfigMap frissítése | Újraindítás után megjelent a frontend 1.1 felirata. [Előtte](evidence/local-nginx-before-update.html) · [Utána](evidence/local-nginx-after-update.html) |
| 13. Python image frissítése | A Deployment [lecserélte a Podokat](evidence/local-helm-upgrade.txt), mindkét új Pod [`2.0`-t adott vissza](evidence/local-python-rolling-update-verified.txt). |
| 14. Helm telepítés | A release [települt](evidence/local-helm-install.txt), mind a négy Pod futott. |
| 15. Helm upgrade | A `values.yaml`-ban módosított intervallumot [átvette a futó generátor](evidence/local-helm-values-upgrade.txt). |
| 16. Helm uninstall | A [release eltűnt](evidence/local-helm-uninstall.txt), majd a chart [újratelepíthető volt](evidence/local-helm-reinstall.txt). |
