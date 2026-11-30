import math


class LowPass:
    def __init__(self):
        self.y = None

    def __call__(self, x, alpha):
        self.y = x if self.y is None else alpha * x + (1 - alpha) * self.y
        return self.y


class OneEuro:
    """Filtro One Euro (Casiez et al. 2012). fc_min: reposo; beta: velocidad."""

    def __init__(self, fc_min=1.0, beta=0.05, d_cutoff=1.0):
        self.fc_min, self.beta, self.d_cutoff = fc_min, beta, d_cutoff
        self.x_f, self.dx_f = LowPass(), LowPass()
        self.t_prev = None
        self.x_prev = None

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x, t):
        if self.t_prev is None:
            self.t_prev, self.x_prev = t, x
            return self.x_f(x, 1.0)
        dt = max(t - self.t_prev, 1e-6)
        dx = (x - self.x_prev) / dt
        dx_hat = self.dx_f(dx, self._alpha(self.d_cutoff, dt))
        fc = self.fc_min + self.beta * abs(dx_hat)
        self.t_prev, self.x_prev = t, x
        return self.x_f(x, self._alpha(fc, dt))