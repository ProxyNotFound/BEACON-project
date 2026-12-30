"""
Priority ordering service powered by BEACON's custom MinHeap.
Built freshly from database records on each read so changes to request
priority, status, or timestamp are immediately reflected.
"""
from typing import Dict, List, Optional

from apps.core.models import EmergencyRequest
from apps.core.services.min_heap import MinHeap


def _request_priority_key(req: EmergencyRequest) -> tuple[int, float, int]:
    """
    Ordering tuple: (Critical=1, High=2, Normal=3, reported_at timestamp, id).
    Ties in priority are strictly ordered oldest-first (FIFO by reported_at, then id).
    """
    return (req.priority_rank, req.reported_at.timestamp(), req.id or 0)


def build_priority_heap(
    requests_qs: Optional[List[EmergencyRequest]] = None,
) -> tuple[MinHeap[EmergencyRequest], Dict[int, EmergencyRequest]]:
    """
    Build a MinHeap and a built-in ID-lookup dictionary from pending (or supplied) requests.
    """
    if requests_qs is None:
        requests_list = list(
            EmergencyRequest.objects.filter(status=EmergencyRequest.Status.PENDING)
            .select_related("incident_location", "destination_hospital")
        )
    else:
        requests_list = list(requests_qs)

    heap: MinHeap[EmergencyRequest] = MinHeap(key=_request_priority_key)
    request_by_id: Dict[int, EmergencyRequest] = {}

    for req in requests_list:
        heap.insert(req)
        if req.id is not None:
            request_by_id[req.id] = req

    return heap, request_by_id


def get_ordered_pending_requests() -> List[EmergencyRequest]:
    """Return pending emergency requests ordered strictly by MinHeap extraction."""
    heap, _ = build_priority_heap()
    ordered: List[EmergencyRequest] = []
    while not heap.is_empty():
        ordered.append(heap.extract_min())
    return ordered


def get_next_priority_request() -> Optional[EmergencyRequest]:
    """Peek at the highest-urgency pending request without removing it."""
    heap, _ = build_priority_heap()
    if heap.is_empty():
        return None
    return heap.peek()
