from fastapi import APIRouter

from app.api.v1.endpoints import (
    ai,
    ai_copilot,
    audit_logs,
    blog,
    auth,
    bookings,
    customers,
    driver_applications,
    drivers,
    health,
    incidents,
    maintenance,
    mobility,
    organizations,
    payments,
    price_rules,
    profiles,
    refunds,
    reviews,
    schedules,
    showcase,
    social,
    trips,
    users,
    vehicle_costs,
    vehicle_documents,
    vehicles,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(organizations.router, tags=["organizations"])
api_router.include_router(audit_logs.router, prefix="/audit-logs", tags=["audit"])
api_router.include_router(vehicles.router, prefix="/vehicles", tags=["vehicles"])
api_router.include_router(vehicle_documents.router, prefix="/vehicle-documents", tags=["vehicle-documents"])
api_router.include_router(vehicle_costs.router, prefix="/vehicle-costs", tags=["vehicle-costs"])
api_router.include_router(profiles.router, prefix="/profiles", tags=["profiles"])
api_router.include_router(reviews.router, prefix="/reviews", tags=["reviews"])
api_router.include_router(showcase.router, prefix="/showcase", tags=["showcase"])
api_router.include_router(blog.router, prefix="/blog", tags=["blog"])
api_router.include_router(drivers.router, prefix="/drivers", tags=["drivers"])
api_router.include_router(
    driver_applications.router, prefix="/driver-applications", tags=["driver-applications"]
)
api_router.include_router(
    driver_applications.admin_router, prefix="/admin/driver-applications", tags=["driver-applications"]
)
api_router.include_router(customers.router, prefix="/customers", tags=["customers"])
api_router.include_router(bookings.router, prefix="/bookings", tags=["bookings"])
api_router.include_router(trips.router, prefix="/trips", tags=["trips"])
api_router.include_router(
    schedules.router, prefix="/schedules", tags=["schedules"]
)
api_router.include_router(
    price_rules.router, prefix="/price-rules", tags=["price-rules"]
)
api_router.include_router(
    payments.router, prefix="/payments", tags=["payments"]
)
api_router.include_router(
    refunds.router, prefix="/refunds", tags=["refunds"]
)
api_router.include_router(incidents.router, tags=["incidents"])
api_router.include_router(maintenance.router, tags=["maintenance"])
api_router.include_router(mobility.router, prefix="/mobility", tags=["mobility"])
api_router.include_router(social.router, prefix="/social", tags=["social"])
api_router.include_router(ai.router, prefix="/ai", tags=["ai"])
api_router.include_router(ai_copilot.router, prefix="/ai", tags=["ai-copilot"])
