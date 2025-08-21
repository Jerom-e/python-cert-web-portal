# 🔐 Cert Web Portal (kubernetes-crt-dif)

A lightweight **Python/Flask web interface** running in Kubernetes to easily retrieve TLS certificates issued by **cert-manager**.

---

## 🎯 Objectifs

- Entrer un **FQDN** et récupérer automatiquement son certificat.
- Télécharger `tls.crt` et `tls.key` extraits depuis un Secret Kubernetes.
- Fournir aux équipes une **interface simple et sécurisée**, sans interaction directe avec `kubectl`.

---

## 🚀 Valeur ajoutée 

- **Facilite la vie des équipes DevOps** : plus besoin de manipuler des commandes complexes.  
- **Sécurité renforcée** : accès limité à un namespace + options d’authentification.  
- **Gain de temps** : mise à disposition immédiate des certificats via une interface intuitive.  
- **Standardisation** : solution réutilisable pour plusieurs projets Kubernetes.  

---

## ⚙️ Déploiement

```bash
kubectl apply -k k8s/
```
