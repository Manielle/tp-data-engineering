# Image ML du module Feature engineering & explicabilité
FROM python:3.12-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential curl git \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

# Contrôle à la construction : toutes les bibliothèques du module s'importent ensemble
RUN python -c "import sklearn, shap, lime, mlflow, feast, fastapi, statsmodels; \
print('sklearn', sklearn.__version__, '| mlflow', mlflow.__version__, '| feast', feast.__version__, '| shap', shap.__version__)"

# Même UID que les autres conteneurs du kit (fichiers partagés dans ./data)
RUN useradd -u 50000 -g 0 -m -d /home/ml ml && mkdir -p /workspace && chown 50000:0 /workspace
ENV PYTHONPATH=/workspace/ml \
    MLFLOW_TRACKING_URI=http://mlflow:5000 \
    FE_DATA_DIR=/opt/data/fe \
    FEAST_REPO=/workspace/ml/feature_repo \
    HOME=/home/ml
USER ml
WORKDIR /workspace
