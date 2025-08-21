# Cert Web Portal (kubernetes-crt-dif)

Une interface web simple hébergée dans Kubernetes pour récupérer les certificats TLS générés par cert-manager.

## Objectif
- Entrer un FQDN
- Télécharger `tls.crt` et `tls.key` extraits depuis un Secret Kubernetes
- Interface web légère (Flask + Bootstrap)

## Déploiement

```bash
kubectl apply -k k8s/
```

## Accès
- Interne au cluster (ClusterIP)
- Ajoutez un Ingress pour un accès depuis le LAN

## Sécurité
- RBAC restreint à un namespace
- Possibilité de restreindre les FQDN ou d'ajouter un .htpasswd

## Pour tester localement

```bash
docker build -t cert-web-portal .
docker run -p 5000:5000 --env NAMESPACE=default cert-web-portal
```

## Dossier
- `app/` : code Flask
- `k8s/` : fichiers Kubernetes YAML