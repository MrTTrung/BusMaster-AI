"""Vietnamese messages for 401, 403, 404, 409, 422 and 429 responses.

SM-K started with 409 and 422; full product integration (2026-12-25) extended the
same envelope to 401/403/404/429 so no screen shows raw English to a user.

The response keeps everything it had and gains two fields:

    {"detail": <unchanged: the original text, list or object, for debugging>,
     "code": "STOP_NOT_APPROVED",      # stable, machine-readable
     "message": "Điểm dừng ... chưa được duyệt."}   # for people, in Vietnamese

422 validation items (a list in ``detail``) keep loc/msg/type and gain
``msg_vi``. Clients show ``message`` (and ``msg_vi`` per field); scripts and
tests may keep reading ``detail``. A message without a translation gets a
generic Vietnamese sentence for its status, and its code still identifies it.
"""

from __future__ import annotations

import logging
import math
import re
from typing import Any

from fastapi import HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, ProgrammingError

logger = logging.getLogger("app.errors")

GENERIC = {
    401: ("UNAUTHENTICATED", "Phiên đăng nhập đã hết hạn hoặc không hợp lệ. Vui lòng đăng nhập lại."),
    403: ("FORBIDDEN", "Bạn không có quyền thực hiện thao tác này."),
    404: ("NOT_FOUND", "Không tìm thấy dữ liệu yêu cầu, hoặc dữ liệu nằm ngoài phạm vi bạn được xem."),
    429: ("TOO_MANY_REQUESTS", "Bạn đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau."),
    409: ("CONFLICT", "Yêu cầu xung đột với dữ liệu hiện tại. Vui lòng tải lại trang và thử lại."),
    422: ("UNPROCESSABLE", "Dữ liệu gửi lên không hợp lệ."),
}
TRANSLATED_STATUSES = frozenset(GENERIC)

# Exact English details -> (code, Vietnamese message).
MESSAGES: dict[str, tuple[str, str]] = {
    # 401 / 403 / 429: authentication, access, limits
    "Not authenticated": ("UNAUTHENTICATED", "Bạn cần đăng nhập để tiếp tục."),
    "Incorrect email or password": ("INVALID_CREDENTIALS", "Email hoặc mật khẩu không đúng."),
    "Account is inactive": ("ACCOUNT_INACTIVE", "Tài khoản đã bị vô hiệu hoá. Vui lòng liên hệ quản trị viên."),
    "Organization is inactive": ("ORGANIZATION_INACTIVE", "Công ty của tài khoản này đang tạm ngưng hoạt động."),
    "Insufficient permissions": ("FORBIDDEN", "Bạn không có quyền thực hiện thao tác này."),
    "STAFF can only use its own branch": ("OTHER_BRANCH", "Nhân viên chỉ thao tác được trên chi nhánh của mình."),
    "You do not have access to this trip": ("NO_ACCESS", "Bạn không có quyền xem chuyến này."),
    "You do not have access to this booking": ("NO_ACCESS", "Bạn không có quyền xem đơn này."),
    "You cannot create a booking for another customer": ("NO_ACCESS", "Bạn không thể đặt vé thay cho khách hàng khác."),
    "Customers cannot set booking prices": ("NO_ACCESS", "Khách hàng không tự đặt giá cho đơn."),
    "Demo organizations are not available on this deployment": (
        "DEMO_NOT_HERE", "Tổ chức demo không được dùng trên môi trường này."),
    "Too many failed login attempts. Try again later.": (
        "LOGIN_RATE_LIMITED", "Bạn đã đăng nhập sai quá nhiều lần. Vui lòng thử lại sau ít phút."),
    "Profile not created yet": ("PROFILE_NOT_FOUND", "Hồ sơ chưa được tạo."),
    "Too many comments, try again later": ("COMMENT_RATE_LIMITED", "Bạn bình luận quá nhanh. Vui lòng thử lại sau ít phút."),
    "Too many reports, try again later": ("COMMENT_REPORT_RATE_LIMITED", "Bạn báo cáo quá nhanh. Vui lòng thử lại sau ít phút."),
    # guest booking (D-03, D-04)
    "Guest booking is switched off": ("GUEST_BOOKING_OFF", "Đặt vé không cần tài khoản đang tạm tắt. Vui lòng đăng nhập để đặt."),
    "Too many guest bookings, try again later": ("GUEST_BOOKING_RATE_LIMITED", "Bạn đặt vé quá nhiều lần. Vui lòng thử lại sau hoặc liên hệ nhà xe."),
    "Too many booking lookups, try again later": ("GUEST_LOOKUP_RATE_LIMITED", "Bạn tra cứu sai quá nhiều lần. Vui lòng thử lại sau ít phút."),
    "Too many seats for a guest booking": ("GUEST_TOO_MANY_SEATS", "Số ghế vượt quá mức cho phép khi đặt không cần tài khoản. Vui lòng đăng nhập để đặt."),
    "This booking request was already used: please start again": ("GUEST_REQUEST_REUSED", "Yêu cầu đặt vé này đã được dùng. Vui lòng mở lại biểu mẫu và đặt lại."),
    "Guest booking not found": ("GUEST_BOOKING_NOT_FOUND", "Không tìm thấy vé khớp với mã đặt chỗ và số điện thoại này."),
    # Social Mobility (SOC-5)
    "Comment is empty": ("COMMENT_EMPTY", "Bình luận không được để trống."),
    "Comment is too long": ("COMMENT_TOO_LONG", "Bình luận quá dài (tối đa 1000 ký tự)."),
    "Reply to the original comment": ("REPLY_DEPTH", "Chỉ trả lời được bình luận gốc."),
    "This comment is no longer visible": ("COMMENT_NOT_VISIBLE", "Bình luận này không còn hiển thị."),
    "Duplicate comment": ("DUPLICATE_COMMENT", "Bạn vừa gửi bình luận giống hệt."),
    "Only a visible comment can be changed": ("COMMENT_NOT_EDITABLE", "Chỉ sửa hoặc xoá được bình luận đang hiển thị."),
    "You cannot report your own comment": ("REPORT_OWN", "Bạn không thể báo cáo bình luận của chính mình."),
    "You already reported this comment": ("DUPLICATE_REPORT", "Bạn đã báo cáo bình luận này."),
    "Only a hidden comment can be shown again": ("COMMENT_NOT_HIDDEN", "Chỉ hiện lại được bình luận đang bị ẩn."),
    "The report is already handled": ("REPORT_HANDLED", "Báo cáo này đã được xử lý."),
    # duplicates / concurrent changes
    "Duplicate value": ("DUPLICATE", "Dữ liệu bị trùng với dữ liệu đã có."),
    "License plate already exists": ("DUPLICATE_PLATE", "Biển số xe đã tồn tại."),
    "License number already exists": ("DUPLICATE_LICENSE_NUMBER", "Số giấy phép lái xe đã tồn tại."),
    "Email already exists": ("DUPLICATE_EMAIL", "Email đã được dùng cho một tài khoản khác."),
    "Phone number already used by another account": ("DUPLICATE_PHONE", "Số điện thoại đã được dùng cho một tài khoản khác."),
    "A category with this name already exists": ("DUPLICATE_CATEGORY", "Đã có danh mục cùng tên."),
    "A route with this code already exists": ("DUPLICATE_ROUTE_CODE", "Đã có tuyến cùng mã."),
    "A stop with this code already exists": ("DUPLICATE_STOP_CODE", "Đã có điểm dừng cùng mã."),
    "Customer already exists for this user": ("CUSTOMER_EXISTS", "Tài khoản này đã có hồ sơ khách hàng."),
    "Driver already exists for this user": ("DRIVER_EXISTS", "Tài khoản này đã có hồ sơ tài xế."),
    "This vehicle already has a document of this type: update it instead": (
        "DOCUMENT_TYPE_EXISTS", "Xe đã có giấy tờ loại này. Hãy cập nhật giấy tờ đó thay vì thêm mới."),
    "You have already reviewed this for that trip": ("REVIEW_EXISTS", "Bạn đã đánh giá mục này cho chuyến đi đó."),
    "Post could not be saved, retry": ("RETRY", "Chưa lưu được bài viết. Vui lòng thử lại."),
    "Post was changed at the same time, retry": ("CONCURRENT_CHANGE", "Bài viết vừa được thay đổi ở nơi khác. Vui lòng tải lại và thử lại."),
    "Profile was changed at the same time, retry": ("CONCURRENT_CHANGE", "Hồ sơ vừa được thay đổi ở nơi khác. Vui lòng tải lại và thử lại."),
    "The seat was just taken: please try again": ("SEAT_TAKEN", "Ghế vừa có người đặt. Vui lòng thử lại."),
    "Booking data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu đơn đặt xung đột với dữ liệu đã có."),
    "Customer data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu khách hàng xung đột với dữ liệu đã có."),
    "Driver data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu tài xế xung đột với dữ liệu đã có."),
    "Incident data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu sự cố xung đột với dữ liệu đã có."),
    "Maintenance data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu bảo dưỡng xung đột với dữ liệu đã có."),
    "Payment data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu thanh toán xung đột với dữ liệu đã có."),
    "Price rule data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu quy tắc giá xung đột với dữ liệu đã có."),
    "Refund data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu hoàn tiền xung đột với dữ liệu đã có."),
    "Schedule data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu lịch xung đột với dữ liệu đã có."),
    "Trip data conflicts with existing data": ("DATA_CONFLICT", "Dữ liệu chuyến xung đột với dữ liệu đã có."),
    "Incident data violates a database rule": ("DATA_RULE", "Dữ liệu sự cố vi phạm ràng buộc dữ liệu."),
    "Maintenance data violates a database rule": ("DATA_RULE", "Dữ liệu bảo dưỡng vi phạm ràng buộc dữ liệu."),
    # demo (SM-K)
    "Demo data cannot be booked": ("DEMO_NOT_BOOKABLE", "Đây là dữ liệu demo: không thể đặt vé hay giao dịch."),
    # Charter bookings (D-10): app/services/charter_states.py, services/trip.py
    "A quoted price is required before QUOTED": ("BOOKING_QUOTE_REQUIRED", "Cần nhập giá báo trước khi chuyển sang Đã báo giá."),
    "A confirmed price is required before CONFIRMED": ("BOOKING_PRICE_REQUIRED", "Cần nhập giá chốt trước khi xác nhận đơn."),
    "Record that the customer agreed before CONFIRMED": (
        "BOOKING_AGREEMENT_REQUIRED", "Cần ghi nhận khách đã đồng ý trước khi xác nhận đơn."),
    "A reason is required to reject or cancel": ("BOOKING_REASON_REQUIRED", "Cần nhập lý do khi từ chối hoặc huỷ đơn."),
    "Only ADMIN can cancel a CONFIRMED booking": ("BOOKING_ADMIN_CANCEL_ONLY", "Chỉ quản trị viên được huỷ đơn đã xác nhận."),
    "The booking still has trips: cancel them first": (
        "BOOKING_HAS_TRIPS", "Đơn còn chuyến chưa huỷ. Hãy huỷ chuyến trước để giải phóng xe và tài xế."),
    "The booking still has active schedules: cancel them first": (
        "BOOKING_HAS_SCHEDULES", "Đơn còn lịch xe đang hiệu lực. Hãy huỷ lịch trước."),
    "Completing needs a finished trip with its actual start and end times": (
        "BOOKING_TRIP_EVIDENCE", "Đơn cần có chuyến đã hoàn thành, có giờ bắt đầu và kết thúc thực tế."),
    "Every trip of the booking must be completed first": ("BOOKING_TRIPS_UNFINISHED", "Mọi chuyến của đơn phải hoàn thành trước."),
    "A closed booking cannot take a new trip": (
        "BOOKING_CLOSED", "Đơn đã hoàn thành, bị từ chối hoặc đã huỷ nên không nhận thêm chuyến. Hãy tạo đơn mới."),
    "A cancelled booking or trip cannot hold a schedule": (
        "BOOKING_CLOSED", "Đơn hoặc chuyến đã huỷ nên không thể giữ lịch xe và tài xế."),
    "The price behind the current status cannot be removed": (
        "BOOKING_PRICE_LOCKED", "Không thể xoá giá mà trạng thái hiện tại của đơn đang dựa vào."),
    "A reason is required to cancel a trip": ("TRIP_REASON_REQUIRED", "Cần nhập lý do khi huỷ chuyến."),
    "A CANCELLED trip cannot be changed; create a new trip": (
        "TRIP_CANCELLED", "Chuyến đã huỷ nên không sửa hay mở lại được. Hãy tạo chuyến mới."),
    "This trip proves a completed booking and cannot be changed": (
        "TRIP_LOCKED", "Chuyến này là căn cứ hoàn thành đơn nên không sửa được."),
    "The booking is closed: its trip can only be cancelled": (
        "BOOKING_CLOSED", "Đơn đã bị từ chối hoặc đã huỷ nên chỉ có thể huỷ chuyến."),
    # Shared Ride: stops, routes, trips, bookings
    "lat and lng must be given together": ("COORDINATES_INCOMPLETE", "Cần nhập cả vĩ độ và kinh độ, hoặc bỏ trống cả hai."),
    "Only ADMIN can change a stop after approval": ("STOP_LOCKED", "Chỉ quản trị viên được sửa điểm dừng đã duyệt."),
    "The stop is used by a trip that has not finished": ("STOP_IN_USE", "Điểm dừng đang được dùng cho một chuyến chưa kết thúc."),
    "approval_authority and approval_reference are required to approve a stop": (
        "STOP_APPROVAL_BASIS_REQUIRED", "Cần nhập đơn vị/cơ quan phê duyệt và số văn bản/căn cứ để duyệt điểm dừng."),
    "approval_document_date cannot be in the future": ("STOP_APPROVAL_DATE_FUTURE", "Ngày văn bản phê duyệt không được ở tương lai."),
    "A stop appears twice on the route": ("ROUTE_STOP_REPEATED", "Một điểm dừng xuất hiện hai lần trên tuyến."),
    "minutes_from_start must start at 0 and strictly increase": (
        "ROUTE_MINUTES_INVALID", "Số phút từ điểm đầu phải bắt đầu từ 0 và tăng dần."),
    "The first stop must allow pickup and the last must allow drop-off": (
        "ROUTE_ENDS_INVALID", "Điểm đầu phải cho đón khách và điểm cuối phải cho trả khách."),
    "The route already has trips; create a new route instead": (
        "ROUTE_HAS_TRIPS", "Tuyến đã có chuyến. Hãy tạo tuyến mới thay vì sửa tuyến này."),
    "The route is not active": ("ROUTE_INACTIVE", "Tuyến đang ngừng hoạt động."),
    "A stop pair appears twice": ("FARE_PAIR_REPEATED", "Một cặp điểm đón–trả xuất hiện hai lần."),
    "Both stops must be on the route": ("FARE_STOP_NOT_ON_ROUTE", "Cả hai điểm phải thuộc tuyến."),
    "The drop-off stop must come after the pickup stop": ("DROPOFF_BEFORE_PICKUP", "Điểm trả phải nằm sau điểm đón."),
    "Every stop of the route must be approved": ("ROUTE_STOP_NOT_APPROVED", "Mọi điểm dừng của tuyến phải được duyệt."),
    "Every stop of the trip must be approved": ("TRIP_STOP_NOT_APPROVED", "Mọi điểm dừng của chuyến phải được duyệt."),
    "departure_time must be in the future": ("DEPARTURE_IN_PAST", "Giờ khởi hành phải ở tương lai."),
    "seat_capacity cannot exceed the vehicle's seats": ("SEATS_OVER_VEHICLE", "Số ghế bán không được vượt quá số ghế của xe."),
    "Seats already sold do not fit the new capacity": ("SEATS_ALREADY_SOLD", "Số ghế đã bán vượt quá sức chứa mới."),
    "The trip has active bookings: cancel or move them first": (
        "TRIP_HAS_BOOKINGS", "Chuyến còn vé đang hiệu lực: hãy huỷ hoặc chuyển vé trước."),
    "The trip has bookings; its departure time cannot change": (
        "TRIP_TIME_LOCKED", "Chuyến đã có vé nên không đổi được giờ khởi hành."),
    "The trip is not open for booking": ("TRIP_NOT_OPEN", "Chuyến chưa mở bán vé."),
    "The trip is not in progress": ("TRIP_NOT_IN_PROGRESS", "Chuyến không đang chạy."),
    "Passengers are still booked or on board: record drop-off or no-show first": (
        "PASSENGERS_ON_BOARD", "Vẫn còn khách đã đặt hoặc đang trên xe: hãy ghi nhận trả khách hoặc vắng mặt trước."),
    "Pickup and drop-off must be stops of this trip": ("STOP_NOT_ON_TRIP", "Điểm đón và điểm trả phải thuộc chuyến này."),
    "Pickup or drop-off is not allowed at the chosen stop": ("STOP_NOT_ALLOWED", "Điểm đã chọn không cho đón hoặc trả khách."),
    "The chosen stop is no longer approved": ("STOP_NO_LONGER_APPROVED", "Điểm dừng đã chọn không còn được duyệt."),
    "The vehicle has already left the pickup stop": ("VEHICLE_LEFT_PICKUP", "Xe đã rời điểm đón."),
    "It is too late to cancel this booking yourself": ("CANCEL_TOO_LATE", "Đã quá hạn để bạn tự huỷ vé này."),
    "This stop is not on the trip": ("STOP_NOT_ON_TRIP", "Điểm dừng này không thuộc chuyến."),
    "Arrival at this stop is already recorded": ("ARRIVAL_RECORDED", "Đã ghi nhận xe đến điểm này."),
    "Departure from this stop is already recorded": ("DEPARTURE_RECORDED", "Đã ghi nhận xe rời điểm này."),
    "Record the arrival at this stop first": ("ARRIVAL_FIRST", "Hãy ghi nhận xe đến điểm này trước."),
    "Record the departure from the previous stop first": ("DEPARTURE_FIRST", "Hãy ghi nhận xe rời điểm trước trước."),
    "Live tracking is only available for an active booking": ("LIVE_NOT_AVAILABLE", "Chỉ theo dõi được chuyến khi vé đang hiệu lực."),
    "Live tracking is only available while the trip is in progress": ("LIVE_NOT_AVAILABLE", "Chỉ theo dõi được khi chuyến đang chạy."),
    "recorded_at is before the trip started": ("LOCATION_BEFORE_START", "Thời điểm ghi vị trí trước lúc chuyến bắt đầu."),
    "recorded_at is in the future": ("LOCATION_IN_FUTURE", "Thời điểm ghi vị trí ở tương lai."),
    "customer_id is required": ("CUSTOMER_REQUIRED", "Cần chọn khách hàng."),
    "customer_id is required for staff/admin bookings": ("CUSTOMER_REQUIRED", "Nhân viên đặt hộ cần chọn khách hàng."),
    "This account has no customer profile": ("NO_CUSTOMER_PROFILE", "Tài khoản này chưa có hồ sơ khách hàng."),
    "Customer profile not found for current user": ("NO_CUSTOMER_PROFILE", "Tài khoản này chưa có hồ sơ khách hàng."),
    "A phone number is required to create the customer profile": (
        "PHONE_REQUIRED", "Cần có số điện thoại để tạo hồ sơ khách hàng."),
    # fleet, drivers, branches
    "The vehicle is not active": ("VEHICLE_INACTIVE", "Xe đang ngừng hoạt động."),
    "The driver is not ACTIVE": ("DRIVER_INACTIVE", "Tài xế không ở trạng thái hoạt động."),
    "The branch is inactive": ("BRANCH_INACTIVE", "Chi nhánh đang ngừng hoạt động."),
    "branch_id is required": ("BRANCH_REQUIRED", "Cần chọn chi nhánh."),
    "Only STAFF accounts are assigned to a branch": ("BRANCH_STAFF_ONLY", "Chỉ tài khoản nhân viên mới được gán chi nhánh."),
    "Only a driver profile whose account has the DRIVER role can be ACTIVE": (
        "DRIVER_ROLE_REQUIRED", "Chỉ hồ sơ tài xế của tài khoản có vai trò tài xế mới được hoạt động."),
    "This driver profile belongs to an account that is no longer a DRIVER": (
        "DRIVER_ROLE_REQUIRED", "Hồ sơ tài xế này thuộc tài khoản không còn vai trò tài xế."),
    "This document is already verified": ("DOCUMENT_VERIFIED", "Giấy tờ đã được xác minh."),
    "expires_on must not be before issued_on": ("DOCUMENT_DATES_INVALID", "Ngày hết hạn không được trước ngày cấp."),
    "title is required for an OTHER document": ("DOCUMENT_TITLE_REQUIRED", "Giấy tờ loại Khác cần có tiêu đề."),
    "The trip was not run by this vehicle": ("COST_TRIP_VEHICLE", "Chuyến này không do xe đã chọn chạy."),
    "Cost is already voided": ("COST_VOIDED", "Khoản chi phí đã bị huỷ."),
    "incurred_on cannot be in the future": ("COST_DATE_FUTURE", "Ngày phát sinh chi phí không được ở tương lai."),
    "date_from must not be after date_to": ("DATE_RANGE_INVALID", "Ngày bắt đầu không được sau ngày kết thúc."),
    "Payment amount must be greater than zero": ("AMOUNT_NOT_POSITIVE", "Số tiền thanh toán phải lớn hơn 0."),
    "Refund amount must be greater than zero": ("AMOUNT_NOT_POSITIVE", "Số tiền hoàn phải lớn hơn 0."),
    "Refund total exceeds the payment amount": ("REFUND_OVER_PAYMENT", "Tổng tiền hoàn vượt quá số tiền đã thanh toán."),
    "Unsupported refund status": ("REFUND_STATUS_INVALID", "Trạng thái hoàn tiền không được hỗ trợ."),
    # schedules and dates
    "end_date must not be earlier than start_date": ("DATE_RANGE_INVALID", "Ngày kết thúc không được trước ngày bắt đầu."),
    "end_time must be later than start_time": ("TIME_RANGE_INVALID", "Giờ kết thúc phải sau giờ bắt đầu."),
    "effective_to must not be earlier than effective_from": ("DATE_RANGE_INVALID", "Ngày hết hiệu lực không được trước ngày bắt đầu hiệu lực."),
    "return_time must be later than departure_time": ("TIME_RANGE_INVALID", "Giờ về phải sau giờ đi."),
    "The booking needs a return_time before a trip is assigned": (
        "TRIP_END_REQUIRED", "Đơn chưa có giờ về (giờ kết thúc dự kiến). Hãy bổ sung giờ về trước khi xếp xe và tài xế."),
    "return_time cannot be removed while the booking has trips": (
        "TRIP_END_IN_USE", "Đơn đang có chuyến nên không thể bỏ trống giờ về."),
    "The trip was changed by someone else, please try again": (
        "CHANGED_MEANWHILE", "Chuyến vừa được người khác thay đổi. Vui lòng tải lại và thử lại."),
    "actual_end must not be earlier than actual_start": ("TIME_RANGE_INVALID", "Giờ kết thúc thực tế không được trước giờ bắt đầu."),
    # accounts
    "You cannot change your own role": ("OWN_ROLE", "Bạn không thể tự đổi vai trò của mình."),
    "You cannot deactivate your own account": ("OWN_ACCOUNT", "Bạn không thể tự khoá tài khoản của mình."),
    "The last active ADMIN cannot be demoted or deactivated": (
        "LAST_ADMIN", "Không thể hạ quyền hoặc khoá quản trị viên đang hoạt động cuối cùng."),
    "Unknown role filter": ("ROLE_FILTER_INVALID", "Bộ lọc vai trò không hợp lệ."),
    "Fields cannot be null": ("NULL_FIELD", "Các trường không được để trống."),
    "Name must not be null": ("NULL_FIELD", "Tên không được để trống."),
    "is_active must not be null": ("NULL_FIELD", "Trạng thái hoạt động không được để trống."),
    "Exactly one of vehicle_type or seat_capacity is required": (
        "PRICE_RULE_TARGET", "Cần nhập đúng một trong hai: loại xe hoặc số ghế."),
    # reviews, profiles, blog
    "A review can be written only after the trip is completed": (
        "REVIEW_TOO_EARLY", "Chỉ đánh giá được sau khi chuyến đi hoàn thành."),
    "Only a profile waiting for review can be reviewed": ("PROFILE_NOT_PENDING", "Chỉ duyệt được hồ sơ đang chờ duyệt."),
    "Only a post waiting for review can be reviewed": ("POST_NOT_PENDING", "Chỉ duyệt được bài viết đang chờ duyệt."),
    "Post is not public": ("POST_NOT_PUBLIC", "Bài viết chưa được công khai."),
    "Category not found or inactive": ("CATEGORY_UNUSABLE", "Danh mục không tồn tại hoặc đang tắt."),
    "body is required before review": ("BODY_REQUIRED", "Cần có nội dung trước khi gửi duyệt."),
    "Remove the editorial notes [[BIÊN TẬP: ...]] before review": (
        "EDITORIAL_NOTES_LEFT", "Hãy xoá các ghi chú [[BIÊN TẬP: ...]] trước khi gửi duyệt hoặc duyệt."),
    "reason (at least 5 characters) is required": ("REASON_REQUIRED", "Cần nhập lý do (ít nhất 5 ký tự)."),
}

# Details built with values: (pattern, code, Vietnamese template using the named groups).
PATTERNS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"Stop (?P<x>\S+) is not approved"), "STOP_NOT_APPROVED", "Điểm dừng {x} chưa được duyệt."),
    (re.compile(r"Stop (?P<x>\S+) is not a stop of this branch"), "STOP_OTHER_BRANCH", "Điểm dừng {x} không thuộc chi nhánh này."),
    (re.compile(r"Not enough seats on this part of the trip: (?P<x>\d+) left"), "NOT_ENOUGH_SEATS",
     "Không đủ ghế trên chặng này: còn {x} ghế."),
    (re.compile(r"Only a SCHEDULED trip can be opened \(it is (?P<x>\w+)\)"), "TRIP_NOT_SCHEDULED",
     "Chỉ mở bán được chuyến đang lên lịch (chuyến đang ở trạng thái {x})."),
    (re.compile(r"A (?P<x>\w+) (?P<what>booking|trip|post|profile|comment) cannot (?:be [a-z ]+|change to \w+)"),
     "STATUS_TRANSITION", "Không thể thực hiện thao tác này với {what} ở trạng thái {x}."),
    (re.compile(r"This driver still has (?P<x>\d+) unfinished trip\(s\); reassign or complete them first"),
     "DRIVER_HAS_TRIPS", "Tài xế còn {x} chuyến chưa xong: hãy phân công lại hoặc hoàn thành trước."),
    (re.compile(r"role_change_reason \(at least (?P<x>\d+) characters\) is required to change a role"),
     "ROLE_REASON_REQUIRED", "Cần nhập lý do đổi vai trò (ít nhất {x} ký tự)."),
    (re.compile(r"Invalid refund status transition:.*"), "REFUND_TRANSITION", "Không thể chuyển trạng thái hoàn tiền như vậy."),
    (re.compile(r"Refund amount exceeds the remaining refundable amount.*"), "REFUND_OVER_REMAINING",
     "Số tiền hoàn vượt quá số tiền còn được hoàn."),
    (re.compile(r"The review is already\b.*"), "REVIEW_STATE", "Đánh giá đã ở trạng thái này."),
    (re.compile(r"(?P<a>\w+) and (?P<b>\w+) must use the same\b.*"), "TIMEZONE_MISMATCH",
     "Hai mốc thời gian phải dùng cùng múi giờ."),
    (re.compile(r"(?P<x>[\w, ]+) is required before review"), "FIELDS_REQUIRED", "Cần nhập đủ thông tin trước khi gửi duyệt."),
    (re.compile(r"(?P<x>\w+) cannot be null"), "NULL_FIELD", "Trường {x} không được để trống."),
    (re.compile(r"Status must be one of: .*"), "STATUS_INVALID", "Trạng thái không hợp lệ."),
]
WHAT = {"booking": "đơn/vé", "trip": "chuyến", "post": "bài viết", "profile": "hồ sơ", "comment": "bình luận"}

# "<Thing> not found" (404) -> the thing in Vietnamese; the code names it, e.g. VEHICLE_NOT_FOUND.
_NOT_FOUND = re.compile(r"(?P<what>[A-Z][A-Za-z ]{1,40}?) not found")
NOT_FOUND_WHAT = {
    "vehicle": "xe", "vehicles": "xe", "trip": "chuyến", "booking": "đơn/vé", "user": "tài khoản",
    "driver": "tài xế", "drivers": "tài xế", "post": "bài viết", "payment": "thanh toán",
    "customer": "khách hàng", "schedule": "lịch điều hành", "price rule": "quy tắc giá",
    "refund": "yêu cầu hoàn tiền", "category": "danh mục", "incident": "sự cố",
    "maintenance record": "lịch bảo dưỡng", "driver profile": "hồ sơ tài xế", "review": "đánh giá",
    "branch": "chi nhánh", "cost": "khoản chi phí", "document": "giấy tờ", "organization": "công ty",
    "route": "tuyến", "stop": "điểm dừng", "comment": "bình luận", "notification": "thông báo",
    "report": "báo cáo", "operator": "nhà xe",
}

_VIETNAMESE = re.compile(r"[ăâđêôơưáàảãạấầẩẫậắằẳẵặéèẻẽẹếềểễệíìỉĩịóòỏõọốồổỗộớờởỡợúùủũụứừửữựýỳỷỹỵ]", re.IGNORECASE)

# pydantic error type -> Vietnamese (ctx values are filled in when present).
VALIDATION = {
    "missing": "Bắt buộc nhập.",
    "string_too_short": "Quá ngắn (tối thiểu {min_length} ký tự).",
    "string_too_long": "Quá dài (tối đa {max_length} ký tự).",
    "too_short": "Quá ít phần tử (tối thiểu {min_length}).",
    "too_long": "Quá nhiều phần tử (tối đa {max_length}).",
    "greater_than": "Phải lớn hơn {gt}.",
    "greater_than_equal": "Phải lớn hơn hoặc bằng {ge}.",
    "less_than": "Phải nhỏ hơn {lt}.",
    "less_than_equal": "Phải nhỏ hơn hoặc bằng {le}.",
    "int_parsing": "Phải là số nguyên.",
    "int_type": "Phải là số nguyên.",
    "int_from_float": "Phải là số nguyên.",
    "float_parsing": "Phải là số.",
    "decimal_parsing": "Phải là số.",
    "decimal_max_digits": "Quá nhiều chữ số.",
    "decimal_max_places": "Quá nhiều chữ số thập phân.",
    "bool_parsing": "Phải là đúng hoặc sai.",
    "date_parsing": "Ngày không hợp lệ (YYYY-MM-DD).",
    "date_from_datetime_parsing": "Ngày không hợp lệ (YYYY-MM-DD).",
    "datetime_parsing": "Thời gian không hợp lệ.",
    "datetime_from_date_parsing": "Thời gian không hợp lệ.",
    "uuid_parsing": "Mã định danh không hợp lệ.",
    "literal_error": "Giá trị không được chấp nhận.",
    "enum": "Giá trị không được chấp nhận.",
    "extra_forbidden": "Trường này không được chấp nhận.",
    "string_type": "Phải là chuỗi ký tự.",
    "list_type": "Phải là danh sách.",
    "json_invalid": "JSON không hợp lệ.",
    "model_attributes_type": "Dữ liệu không đúng định dạng.",
    "dict_type": "Dữ liệu không đúng định dạng.",
}


def translate(status_code: int, detail: Any) -> tuple[str, str]:
    """(code, Vietnamese message) for a 401/403/404/409/422/429 detail."""
    generic_code, generic_message = GENERIC.get(status_code, GENERIC[409])
    if isinstance(detail, dict):
        code = str(detail.get("code") or generic_code).upper()
        message = detail.get("message")
        return code, message if isinstance(message, str) and message.strip() else generic_message
    if not isinstance(detail, str) or not detail.strip():
        return generic_code, generic_message
    text = detail.strip()
    if text in MESSAGES:
        return MESSAGES[text]
    if status_code == 404:
        match = _NOT_FOUND.fullmatch(text)
        key = match.group("what").lower() if match else ""
        key = {"vehicles": "vehicle", "drivers": "driver"}.get(key, key)  # profile kinds are plural
        what = NOT_FOUND_WHAT.get(key)
        if what:
            code = key.upper().replace(" ", "_") + "_NOT_FOUND"
            return code, f"Không tìm thấy {what}, hoặc {what} nằm ngoài phạm vi bạn được xem."
    for pattern, code, template in PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            groups = {k: (v or "") for k, v in match.groupdict().items()}
            if "what" in groups:
                groups["what"] = WHAT.get(groups["what"], groups["what"])
            return code, template.format(**groups)
    if _VIETNAMESE.search(text):  # already written for people
        return generic_code, text
    return generic_code, generic_message


def _field(loc: list) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path")]
    return ".".join(parts)


def _validation_item_vi(item: dict) -> str:
    kind = item.get("type", "")
    template = VALIDATION.get(kind)
    if template:
        try:
            return template.format(**(item.get("ctx") or {}))
        except (KeyError, IndexError, ValueError):
            return template.split(" (")[0].rstrip(".") + "."
    msg = str(item.get("msg", ""))
    if kind == "value_error":
        msg = msg.removeprefix("Value error, ")
        return msg if _VIETNAMESE.search(msg) else f"Giá trị không hợp lệ: {msg}"
    return "Giá trị không hợp lệ."


_SURROGATE = re.compile("[\ud800-\udfff]")


def _writable(value: Any) -> Any:
    """An error echoes what the caller sent, and JSON lets a caller send text no response can carry: half of a
    surrogate pair, NaN, Infinity. Those become a replacement character or a word; everything else is unchanged."""
    if isinstance(value, str):
        return _SURROGATE.sub("\ufffd", value)
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, dict):
        return {_writable(k): _writable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_writable(v) for v in value]
    return value


def _body(status_code: int, detail: Any, code: str, message: str) -> dict:
    return {"detail": detail, "code": code, "message": message}


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    headers = getattr(exc, "headers", None)
    if exc.status_code not in TRANSLATED_STATUSES:
        return JSONResponse({"detail": _writable(exc.detail)}, status_code=exc.status_code, headers=headers)
    code, message = translate(exc.status_code, exc.detail)
    return JSONResponse(_writable(jsonable_encoder(_body(exc.status_code, exc.detail, code, message))),
                        status_code=exc.status_code, headers=headers)


async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    as_text = {bytes: lambda b: b.decode("utf-8", "replace")}  # a body that is not JSON arrives as bytes
    try:
        items = _writable(jsonable_encoder(exc.errors(), custom_encoder=as_text))
    except RecursionError:  # nested too deeply to echo: name the problem without the input
        items = _writable(jsonable_encoder([{k: v for k, v in e.items() if k != "input"} for e in exc.errors()], custom_encoder=as_text))
    issues: list[str] = []
    for item in items:
        item["msg_vi"] = _validation_item_vi(item)
        field = _field(item.get("loc") or [])
        issues.append(f"{field}: {item['msg_vi']}" if field else item["msg_vi"])
    shown = "; ".join(issues[:3]) + (f" (và {len(issues) - 3} lỗi khác)" if len(issues) > 3 else "")
    message = f"Dữ liệu gửi lên không hợp lệ: {shown}" if shown else GENERIC[422][1]
    return JSONResponse(_body(422, items, "VALIDATION_ERROR", message), status_code=422)


SCHEMA_OUTDATED = "Máy chủ chưa sẵn sàng cho chức năng này: cơ sở dữ liệu chưa được nâng cấp. Quản trị viên cần chạy migration."


async def database_error_handler(request: Request, exc: ProgrammingError) -> JSONResponse:
    """A table or column of a migration not applied yet → a named 503. Any other SQL error stays a 500."""
    if getattr(exc.orig, "sqlstate", None) not in ("42P01", "42703"):  # undefined_table, undefined_column
        raise exc
    logger.error("%s %s: database schema is behind the code", request.method, request.url.path, exc_info=exc)
    return JSONResponse({"detail": "Database schema is behind the application", "code": "DATABASE_NOT_MIGRATED",
                         "message": SCHEMA_OUTDATED}, status_code=503)


UNSTORABLE_TEXT = "Dữ liệu gửi lên chứa ký tự không hợp lệ. Vui lòng xóa ký tự lạ rồi thử lại."


async def unstorable_text_handler(request: Request, exc: DataError | UnicodeEncodeError) -> JSONResponse:
    """Text the database cannot hold (NUL, half of a surrogate pair) is the caller's mistake → 422.
    Any other data error stays a 500. Neither the text nor the SQL is returned or logged."""
    if isinstance(exc, UnicodeEncodeError):
        invalid = exc.reason == "surrogates not allowed"
    else:  # character_not_in_repertoire, untranslatable_character; the driver itself refuses NUL, without a sqlstate
        state = getattr(exc.orig, "sqlstate", None)
        invalid = state in ("22021", "22P05") or (state is None and "NUL (0x00)" in str(exc.orig))
    if not invalid:
        raise exc
    logger.warning("%s %s: refused text with invalid characters", request.method, request.url.path)
    return JSONResponse(_body(422, "Text contains invalid characters", "INVALID_TEXT", UNSTORABLE_TEXT), status_code=422)


def install(app) -> None:
    from starlette.exceptions import HTTPException as StarletteHTTPException
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(ProgrammingError, database_error_handler)
    app.add_exception_handler(DataError, unstorable_text_handler)
    app.add_exception_handler(UnicodeEncodeError, unstorable_text_handler)
