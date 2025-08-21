from flask import Flask, request, send_file, render_template, redirect, url_for, session
from werkzeug.utils import secure_filename
from kubernetes import client, config
import base64, os, uuid, time, zipfile

app = Flask(__name__)
app.secret_key = 'change_this_to_a_random_secret'

UPLOAD_FOLDER = '/tmp/kubeconfigs'
TMP_CERT_FOLDER = '/tmp/certs'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(TMP_CERT_FOLDER, exist_ok=True)

def get_existing_tls_certs(kubeconfig_path):
    certs_list = []
    try:
        config.load_kube_config(config_file=kubeconfig_path)
        v1 = client.CoreV1Api()
        namespace = os.getenv('NAMESPACE', 'kubernetes-crt-dif')
        secrets = v1.list_namespaced_secret(namespace)

        for secret in secrets.items:
            if secret.type == 'kubernetes.io/tls' and 'tls.crt' in secret.data and 'tls.key' in secret.data:
                certs_list.append(secret.metadata.name)
    except Exception:
        pass  # tu peux logguer ici
    return certs_list

@app.route('/', methods=['GET', 'POST'])
def index():
    result = {}
    step = 'upload'
    certs_list = []

    if 'kubeconfig' in session:
        certs_list = get_existing_tls_certs(session['kubeconfig'])

    if request.method == 'POST':
        kubeconfig = request.files.get('kubeconfig')
        fqdn = request.form.get('fqdn')

        if kubeconfig and not fqdn:
            filename = f"kubeconfig-{uuid.uuid4()}"
            filepath = os.path.join(UPLOAD_FOLDER, secure_filename(filename))
            kubeconfig.save(filepath)

            session['kubeconfig'] = filepath
            step = 'generate'

            # 🔄 Met à jour la liste des certificats immédiatement après upload
            certs_list = get_existing_tls_certs(filepath)

            return render_template("index.html", step=step, certs=certs_list)

        if fqdn and 'kubeconfig' in session:
            filepath = session['kubeconfig']
            name = fqdn.replace('.', '-')
            secret_name = f"{name}-tls-secret"
            cert_name = f"{name}-tls"
            namespace = os.getenv('NAMESPACE', 'kubernetes-crt-dif')

            try:
                config.load_kube_config(config_file=filepath)
                custom_api = client.CustomObjectsApi()
                v1 = client.CoreV1Api()

                cert_body = {
                    "apiVersion": "cert-manager.io/v1",
                    "kind": "Certificate",
                    "metadata": {"name": cert_name, "namespace": namespace},
                    "spec": {
                        "secretName": secret_name,
                        "duration": "8760h",
                        "renewBefore": "720h",
                        "issuerRef": {
                            "name": "selfsigned-cluster-issuer",
                            "kind": "ClusterIssuer"
                        },
                        "commonName": fqdn,
                        "dnsNames": [fqdn]
                    }
                }

                try:
                    custom_api.create_namespaced_custom_object(
                        group="cert-manager.io",
                        version="v1",
                        namespace=namespace,
                        plural="certificates",
                        body=cert_body
                    )
                except client.exceptions.ApiException as e:
                    if e.status != 409:
                        return render_template("index.html", error=f"Erreur création Certificate : {e}", step='generate', certs=certs_list)

                for _ in range(30):
                    try:
                        secret = v1.read_namespaced_secret(secret_name, namespace)
                        break
                    except client.exceptions.ApiException as e:
                        if e.status == 404:
                            time.sleep(2)
                        else:
                            return render_template("index.html", error=f"Erreur récupération Secret : {e}", step='generate', certs=certs_list)
                else:
                    return render_template("index.html", error="Timeout : certificat non généré à temps.", step='generate', certs=certs_list)

                crt_b64 = secret.data.get('tls.crt')
                key_b64 = secret.data.get('tls.key')

                if not crt_b64 or not key_b64:
                    return render_template("index.html", error="Secret TLS incomplet", step='generate', certs=certs_list)

                cert_path = os.path.join(TMP_CERT_FOLDER, f"{fqdn}.crt")
                key_path = os.path.join(TMP_CERT_FOLDER, f"{fqdn}.key")
                zip_path = os.path.join(TMP_CERT_FOLDER, f"{fqdn}.zip")

                with open(cert_path, "wb") as f:
                    f.write(base64.b64decode(crt_b64))
                with open(key_path, "wb") as f:
                    f.write(base64.b64decode(key_b64))
                with zipfile.ZipFile(zip_path, 'w') as zf:
                    zf.write(cert_path, arcname=f"{fqdn}.crt")
                    zf.write(key_path, arcname=f"{fqdn}.key")

                result = {"fqdn": fqdn}
                step = 'done'
                certs_list = get_existing_tls_certs(filepath)

            except Exception as e:
                return render_template("index.html", error=f"Erreur : {e}", step='generate', certs=certs_list)

    return render_template("index.html", result=result, step=step, certs=certs_list)

@app.route('/download/<which>')
def download(which):
    fqdn = request.args.get('fqdn')
    if not fqdn:
        return "FQDN manquant", 400

    base = os.path.join(TMP_CERT_FOLDER, fqdn)
    if which == "crt":
        return send_file(base + ".crt", as_attachment=True, download_name=f"{fqdn}.crt")
    if which == "key":
        return send_file(base + ".key", as_attachment=True, download_name=f"{fqdn}.key")
    if which == "zip":
        return send_file(base + ".zip", as_attachment=True, download_name=f"{fqdn}.zip")
    return "Invalid", 404

@app.route('/download/secret/<secret_name>/<file_type>')
def download_secret(secret_name, file_type):
    if 'kubeconfig' not in session:
        return "Pas de kubeconfig", 400

    try:
        config.load_kube_config(config_file=session['kubeconfig'])
        v1 = client.CoreV1Api()
        namespace = os.getenv('NAMESPACE', 'kubernetes-crt-dif')
        secret = v1.read_namespaced_secret(secret_name, namespace)

        if file_type == 'crt':
            content = base64.b64decode(secret.data.get('tls.crt', ''))
            filename = f"{secret_name}.crt"
        elif file_type == 'key':
            content = base64.b64decode(secret.data.get('tls.key', ''))
            filename = f"{secret_name}.key"
        else:
            return "Type invalide", 400

        path = os.path.join(TMP_CERT_FOLDER, filename)
        with open(path, "wb") as f:
            f.write(content)

        return send_file(path, as_attachment=True, download_name=filename)

    except Exception as e:
        return f"Erreur: {e}", 500

@app.route('/reset')
def reset():
    session.clear()
    return redirect(url_for('index'))
    
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)