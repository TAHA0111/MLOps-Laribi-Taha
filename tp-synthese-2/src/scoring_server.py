"""Serveur MLflow local sans lanceur uvicorn.exe externe sous Windows."""
import os
import sys

import uvicorn
from mlflow.artifacts import download_artifacts
from mlflow.pyfunc.scoring_server import get_cmd


def main():
    model_uri, host, port = sys.argv[1:4]
    model_path = download_artifacts(model_uri)
    command, environment = get_cmd(model_path, int(port), host)
    os.environ.update(environment)
    uvicorn.run("mlflow.pyfunc.scoring_server.app:app", host=host, port=int(port), workers=1)


if __name__ == "__main__":
    main()
