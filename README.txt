Podok helyreállítása – DHP3J5

A Deployment határozza meg a Pod-sablont és a kívánt példányszámot.
A ReplicaSeteket is a Deployment kezeli, így image-frissítéskor új
ReplicaSetre tud átállni.

A ReplicaSet a kívánt számú Podot tartja fenn. Egy kézzel törölt Pod
helyett a hozzá tartozó sablonból új Podot hoz létre.

A Service állandó DNS-nevet és virtuális IP-címet biztosít. A címkék
alapján kiválasztott, Ready állapotú Podokhoz továbbítja a kéréseket.

A backend két példánya közül az egyik törlésekor a másik tovább
válaszolt a Service-en keresztül, és közben elindult a pótlás.
Az egypéldányos Nginxnél a törlés után rövid kiesést mértem, majd az
új Pod elindulása után újra HTTP 200 érkezett.

A Pod törlésétől önmagában nem változik a HPA által megcélzott
replikaszám. A ReplicaSet pótolja a hiányzó példányt. A HPA a mért
CPU alapján hoz külön skálázási döntést. A kis terheléses törlési
próbán a backend kettőre állt vissza.
