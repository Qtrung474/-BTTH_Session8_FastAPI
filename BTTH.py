from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
from datetime import date
app = FastAPI(title="Logistics Partner API")

carriers = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]
shipments = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING"
    }
]
class CarrierStatus(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"
class ShiftType(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    NIGHT = "NIGHT"
class CarrierBase(BaseModel):
    code: str
    name: str = Field(..., min_length=3, description="Tên đối tác tối thiểu 3 ký tự")
    max_weight_capacity: int = Field(..., gt=0, description="Tải trọng phải lớn hơn 0")
    status: CarrierStatus
class CarrierResponse(CarrierBase):
    id: int
class ShipmentBase(BaseModel):
    carrier_id: int
    order_reference: str
    total_weight: int = Field(..., gt=0, description="Khối lượng phải lớn hơn 0")
    dispatch_date: date
    shift: ShiftType
class ShipmentResponse(ShipmentBase):
    id: int
@app.post("/carriers", response_model=CarrierResponse, status_code=201)
def create_carrier(carrier: CarrierBase):
    if any(c["code"] == carrier.code for c in carriers):
        raise HTTPException(status_code=400, detail="Carrier code must be unique")
    new_id = max((c["id"] for c in carriers), default=0) + 1
    new_carrier = carrier.dict()
    new_carrier["id"] = new_id
    carriers.append(new_carrier)
    return new_carrier
@app.get("/carriers", response_model=List[CarrierResponse])
def get_carriers(
    keyword: Optional[str] = Query(None, description="Tìm kiếm theo code hoặc name"),
    status: Optional[CarrierStatus] = Query(None, description="Lọc theo trạng thái"),
    min_weight: Optional[int] = Query(None, description="Lọc theo tải trọng tối thiểu")
):
    result = carriers
    if keyword:
        kw = keyword.lower()
        result = [c for c in result if kw in c["code"].lower() or kw in c["name"].lower()]
    if status:
        result = [c for c in result if c["status"] == status.value]
    if min_weight is not None:
        result = [c for c in result if c["max_weight_capacity"] >= min_weight]
    return result
@app.get("/carriers/{carrier_id}", response_model=CarrierResponse)
def get_carrier(carrier_id: int):
    carrier = next((c for c in carriers if c["id"] == carrier_id), None)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    return carrier
@app.put("/carriers/{carrier_id}", response_model=CarrierResponse)
def update_carrier(carrier_id: int, updated_data: CarrierBase):
    index = next((i for i, c in enumerate(carriers) if c["id"] == carrier_id), None)
    if index is None:
        raise HTTPException(status_code=404, detail="Carrier not found")
    if any(c["code"] == updated_data.code and c["id"] != carrier_id for c in carriers):
        raise HTTPException(status_code=400, detail="Carrier code must be unique")
    carriers[index].update(updated_data.dict())
    return carriers[index]
@app.delete("/carriers/{carrier_id}", status_code=204)
def delete_carrier(carrier_id: int):
    global carriers
    carrier = next((c for c in carriers if c["id"] == carrier_id), None)
    if not carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
    carriers = [c for c in carriers if c["id"] != carrier_id]
    return
@app.post("/shipments", response_model=ShipmentResponse, status_code=201)
def create_shipment(shipment: ShipmentBase):
    carrier = next((c for c in carriers if c["id"] == shipment.carrier_id), None)
    if not carrier:
        raise HTTPException(status_code=400, detail="Carrier ID does not exist")
    if carrier["status"] != CarrierStatus.ACTIVE.value:
        raise HTTPException(status_code=400, detail="Carrier is not ACTIVE")
    if shipment.total_weight > carrier["max_weight_capacity"]:
        raise HTTPException(status_code=400, detail=f"Total weight exceeds carrier's max capacity ({carrier['max_weight_capacity']})")
    str_date = shipment.dispatch_date.isoformat()
    conflict = next(
        (s for s in shipments 
         if s["carrier_id"] == shipment.carrier_id 
         and s["dispatch_date"] == str_date 
         and s["shift"] == shipment.shift.value), 
        None
    )
    if conflict:
        raise HTTPException(status_code=400, detail="Carrier already has a shipment scheduled for this date and shift")
    new_id = max((s["id"] for s in shipments), default=0) + 1
    new_shipment = shipment.dict()
    new_shipment["id"] = new_id
    new_shipment["dispatch_date"] = str_date
    new_shipment["shift"] = new_shipment["shift"].value
    shipments.append(new_shipment)
    return new_shipment
@app.get("/shipments", response_model=List[ShipmentResponse])
def get_shipments():
    return shipments