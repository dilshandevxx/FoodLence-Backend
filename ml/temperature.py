"""Serializable global temperature scaling for multiclass LinearSVC margins."""
import numpy as np
from scipy.optimize import minimize_scalar
from scipy.special import log_softmax, softmax


class TemperatureClassifier:
    def __init__(self, estimator, texts, targets):
        self.estimator = estimator
        self.classes_ = estimator.classes_
        indices = {label: i for i, label in enumerate(self.classes_)}
        truth = [indices[label] for label in targets]
        margins = estimator.decision_function(texts)

        def loss(log_t):
            log_p = log_softmax(margins / np.exp(log_t), axis=1)
            return -log_p[np.arange(len(truth)), truth].mean()

        result = minimize_scalar(loss, method="bounded", bounds=(-5, 5))
        if not result.success or not np.isfinite(result.fun):
            raise ValueError("Temperature optimization failed")
        self.temperature = float(np.exp(result.x))

    def predict_proba(self, texts):
        return softmax(self.estimator.decision_function(texts) / self.temperature, axis=1)

    def predict(self, texts):
        return self.estimator.predict(texts)
