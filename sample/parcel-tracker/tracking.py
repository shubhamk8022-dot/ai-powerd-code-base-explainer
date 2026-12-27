"""Track each parcel through the shipping process."""

from pricing import shipping_cost

STAGES = ("received", "in transit", "out for delivery", "delivered")


class Parcel:
    def __init__(self, tracking_number, weight_kg, express=False):
        self.tracking_number = tracking_number
        self.cost = shipping_cost(weight_kg, express)
        self.history = [STAGES[0]]

    @property
    def status(self):
        return self.history[-1]

    def advance(self):
        if self.status == STAGES[-1]:
            raise ValueError("Parcel already delivered")
        self.history.append(STAGES[len(self.history)])
        return self.status
