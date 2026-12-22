"""Suivi des essais avec MLflow (facultatif)."""
from importlib.util import find_spec

URI = "sqlite:///mlflow.db"


def summarize(groups: dict[str, list[str]]) -> dict[str, float]:
    sizes = [len(g) for g in groups.values()]
    metrics = {"groupes": len(sizes), "images_groupees": sum(sizes),
               "plus_grand_groupe": max(sizes, default=0)}
    for light in ("jour", "crepuscule", "nuit"):
        metrics[f"images_{light}"] = sum(
            len(g) for name, g in groups.items() if name.startswith(light))
    return metrics


def log_run(params: dict, metrics: dict, artifact=None, uri=URI, experiment="regroup") -> bool:
    if find_spec("mlflow") is None:
        print("MLflow absent : essai non enregistré (pip install mlflow)")
        return False
    import mlflow

    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment(experiment)
    with mlflow.start_run():
        mlflow.log_params(params)
        mlflow.log_metrics(metrics)
        if artifact:
            mlflow.log_artifact(str(artifact))
    return True
