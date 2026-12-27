from tracking import Parcel


class ParcelRegistry:
    def __init__(self):
        self.parcels = {}

    def register(self, number, weight, express=False):
        if number in self.parcels:
            raise ValueError("Duplicate tracking number")
        parcel = Parcel(number, weight, express)
        self.parcels[number] = parcel
        return {"number": number, "price": parcel.cost}

    def lookup(self, number):
        parcel = self.parcels[number]
        return {"status": parcel.status, "events": list(parcel.history)}
