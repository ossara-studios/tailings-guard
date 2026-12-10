"""Simulated control-room operator: answers EAE HMI prompts, resets trips and carries out inspections."""


class Operator:
    """policy: 'approve' (answers yes after `delay_h`) or 'reject' (answers no after `delay_h`)."""

    def __init__(self, policy="approve", delay_h=0.5):
        assert policy in ("approve", "reject")
        self.policy, self.delay_s = policy, delay_h * 3600

    def answer(self, prompt_t, t):
        """Answer to an HMI prompt raised at `prompt_t`, or None if the operator has not answered yet."""
        if t - prompt_t < self.delay_s:
            return None
        return self.policy

    def has_reacted(self, alarm_t, t):
        """For manual actions on an alarm (manual drawdown, trip reset): True once the operator has responded."""
        return t - alarm_t >= self.delay_s

    def inspects(self, due_t, due_set_t, t):
        """The operator plans an inspection to finish 30 min before it is due, but cannot start it before they
        have responded to the request (raised at `due_set_t`)."""
        return t >= max(due_t - 1800, due_set_t + self.delay_s)
