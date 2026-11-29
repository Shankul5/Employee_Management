from decimal import Decimal, InvalidOperation
import calendar
from datetime import timedelta
from django.shortcuts import render, redirect,get_object_or_404
from . import models
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.db.models.deletion import ProtectedError
from django.db.models import Sum, Q
from django.utils import timezone
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.utils.dateparse import parse_date, parse_time
from django.contrib.auth import authenticate, login as auth_login, logout
from django.contrib.auth.decorators import login_required


def simple_form_error(request, required_fields, number_fields=(), date_fields=()):
    for field in required_fields:
        if not request.POST.get(field, "").strip():
            return "Please fill in all required fields."
    for field in number_fields:
        try:
            if Decimal(request.POST.get(field)) < 0:
                return "Amounts cannot be negative."
        except (InvalidOperation, ValueError, TypeError):
            return "Please enter valid numbers."
    for field in date_fields:
        if request.POST.get(field) and not parse_date(request.POST.get(field)):
            return "Please enter valid dates."
    return None


def choice_error(request, field, choices):
    if request.POST.get(field) not in choices:
        return "Please select a valid option."
    return None


def show_form_error(request, error, page, *args):
    messages.error(request, error)
    return redirect(page, *args)


def employee_form_error(request, current_id=None):
    required_fields = ["F_name", "L_name", "email", "phone", "gender", "dob", "M_status",
                       "department", "designation", "J_date", "salary", "address",
                       "city", "state", "pincode"]
    if any(not request.POST.get(field, "").strip() for field in required_fields):
        return "Please fill in all required fields."
    if request.POST.get("status") not in ("0", "1"):
        return "Please select a valid status."
    if request.POST.get("gender") not in ("Male", "Female", "Other"):
        return "Please select a valid gender."
    if request.POST.get("M_status") not in ("Married", "Unmarried"):
        return "Please select a valid marital status."

    email = request.POST.get("email", "").strip()
    try:
        validate_email(email)
    except ValidationError:
        return "Please enter a valid email address."

    existing_email = models.Employee.objects.filter(email__iexact=email)
    if current_id:
        existing_email = existing_email.exclude(id=current_id)
    if existing_email.exists():
        return "This email is already registered."

    try:
        if Decimal(request.POST.get("salary")) < 0:
            return "Salary cannot be negative."
    except (InvalidOperation, ValueError, TypeError):
        return "Please enter a valid salary."

    if not models.Designation.objects.filter(
        id=request.POST.get("designation"),
        department_id=request.POST.get("department")
    ).exists():
        return "Selected designation is not from this department."

    dob = parse_date(request.POST.get("dob", ""))
    joining_date = parse_date(request.POST.get("J_date", ""))
    if not dob or not joining_date:
        return "Please enter valid birth and joining dates."
    if dob >= joining_date:
        return "Joining date must be after the date of birth."

    return None


def salary_form_error(request, current_id=None):
    error = simple_form_error(
        request,
        ["Name", "Month", "Basic_Salary", "Allowance", "Deduction", "P_Date", "PaymentStatus"],
        ["Basic_Salary", "Allowance", "Deduction"],
        ["P_Date"],
    )
    if error:
        return error
    if request.POST.get("PaymentStatus") not in ("Successful", "Failed", "Pending"):
        return "Please select a valid payment status."
    if not models.Employee.objects.filter(id=request.POST.get("Name")).exists():
        return "Please select a valid employee."
    month = request.POST.get("Month", "")
    if len(month) != 7 or not parse_date(month + "-01"):
        return "Please select a valid salary month."
    duplicate_salary = models.Salary.objects.filter(
        employee_id=request.POST.get("Name"), month=month
    )
    if current_id:
        duplicate_salary = duplicate_salary.exclude(id=current_id)
    if duplicate_salary.exists():
        return "A salary record already exists for this employee and month."
    basic = Decimal(request.POST.get("Basic_Salary"))
    allowance = Decimal(request.POST.get("Allowance"))
    deduction = Decimal(request.POST.get("Deduction"))
    if basic + allowance < deduction:
        return "Deduction cannot be greater than the total salary."
    return None

@login_required(login_url="Login")
def home(request):
    today = timezone.localdate()
    current_month = today.strftime("%Y-%m")
    context = {
        "today": today,
        "employee_count": models.Employee.objects.filter(status=True).count(),
        "department_count": models.Department.objects.filter(status=True).count(),
        "today_attendance_count": models.Attendance.objects.filter(date=today, employee__status=True).count(),
        "present_today_count": models.Attendance.objects.filter(date=today, employee__status=True, status=True).count(),
        "absent_today_count": models.Attendance.objects.filter(date=today, employee__status=True, status=False).count(),
        "not_marked_today_count": max(
            models.Employee.objects.filter(status=True).count()
            - models.Attendance.objects.filter(date=today, employee__status=True).count(),
            0,
        ),
        "pending_leave_count": models.Leave.objects.filter(status="Pending").count(),
        "pending_salary_count": models.Salary.objects.filter(payment_status="Pending").count(),
        "paid_salary_total": models.Salary.objects.filter(month=current_month, payment_status="Successful").aggregate(total=Sum("net_salary"))["total"] or 0,
        "pending_salary_total": models.Salary.objects.filter(month=current_month, payment_status="Pending").aggregate(total=Sum("net_salary"))["total"] or 0,
        "recent_employees": models.Employee.objects.order_by("-created_at")[:5],
        "today_attendance": models.Attendance.objects.filter(date=today, employee__status=True).select_related("employee").order_by("-check_in")[:5],
    }
    return render(request, "index.html", context)


@login_required(login_url="Login")
def Employees(request):
    if request.method == "POST":
        error = employee_form_error(request)
        if not request.FILES.get("ProfilePhoto"):
            error = error or "Please choose a profile photo."
        if error:
            return render(request, "Employees.html", {"error": error, "dep": models.Department.objects.all(), "des": models.Designation.objects.all()})
        first_name = request.POST.get("F_name")
        last_name = request.POST.get("L_name")
        email = request.POST.get("email")
        phone = request.POST.get("phone")
        gender = request.POST.get("gender")
        date_of_birth = request.POST.get("dob")
        marital_status = request.POST.get("M_status")
        department_id = request.POST.get("department")
        designation_id = request.POST.get("designation")
        joining_date = request.POST.get("J_date")
        salary = request.POST.get("salary")
        address = request.POST.get("address")
        city = request.POST.get("city")
        state = request.POST.get("state")
        pincode = request.POST.get("pincode")
        profile_image = request.FILES.get("ProfilePhoto")
        status = request.POST.get("status")
        models.Employee.objects.create(
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            gender=gender,
            date_of_birth=date_of_birth,
            marital_status=marital_status,
            department_id=department_id,
            designation_id=designation_id,
            joining_date=joining_date,
            salary=salary,
            address=address,
            city=city,
            state=state,
            pincode=pincode,
            profile_image=profile_image,
            status=status,
        )
        messages.success(request, "Employee added.")
        return redirect("Employees_List")

    return render(request, "Employees.html", {'dep': models.Department.objects.all(), 'des': models.Designation.objects.all()})

@login_required(login_url="Login")
def Employees_List(request):
    search = request.GET.get("search", "").strip()
    data = models.Employee.objects.select_related("department", "designation")
    if search:
        data = data.filter(
            Q(first_name__icontains=search) | Q(last_name__icontains=search)
            | Q(email__icontains=search) | Q(department__name__icontains=search)
            | Q(designation__name__icontains=search)
        )
    return render(request, "Employees_List.html", {"data": data, "search": search})


@login_required(login_url="Login")
def editemployees(request, id):
    employee = get_object_or_404(models.Employee, id=id)
    if request.method == "POST":
        error = employee_form_error(request, employee.id)
        if error:
            return render(request, "editemployees.html", {"error": error, "employee": employee, "dep": models.Department.objects.all(), "des": models.Designation.objects.all()})
        first_name = request.POST.get("F_name")
        last_name = request.POST.get("L_name")
        email = request.POST.get("email")
        phone = request.POST.get("phone")
        gender = request.POST.get("gender")
        date_of_birth = request.POST.get("dob")
        marital_status = request.POST.get("M_status")
        department_id = request.POST.get("department")
        designation_id = request.POST.get("designation")
        joining_date = request.POST.get("J_date")
        salary = request.POST.get("salary")
        address = request.POST.get("address")
        city = request.POST.get("city")
        state = request.POST.get("state")
        pincode = request.POST.get("pincode")
        profile_image = request.FILES.get("ProfilePhoto")
        status = request.POST.get("status") == "1"
        employee.first_name = first_name
        employee.last_name = last_name
        employee.email = email
        employee.phone = phone
        employee.gender = gender
        employee.date_of_birth = date_of_birth
        employee.marital_status = marital_status
        employee.department_id = department_id
        employee.designation_id = designation_id
        employee.joining_date = joining_date
        employee.salary = salary
        employee.address = address
        employee.city = city
        employee.state = state
        employee.pincode = pincode
        if profile_image:
            employee.profile_image = profile_image
        employee.status = status
        employee.save()
        messages.success(request, "Employee updated.")
        return redirect("Employees_List")

    return render(request, "editemployees.html", {'employee': employee, 'dep': models.Department.objects.all(), 'des': models.Designation.objects.all()})

@require_POST
@login_required(login_url="Login")
def deleteemployee(request, id):
    employee = get_object_or_404(models.Employee, id=id)
    try:
        employee.delete()
    except ProtectedError:
        messages.error(
            request,
            "Cannot delete employee. Remove or reassign linked records first.",
        )
    else:
        messages.success(request, "Employee deleted.")

    return redirect("Employees_List")    
@login_required(login_url="Login")
def Department(request):
    if request.method == "POST":
        error = simple_form_error(request, ["Dpt_name", "description", "Status"])
        error = error or choice_error(request, "Status", ("True", "False"))
        if error:
            return show_form_error(request, error, "Department")
        name = request.POST.get("Dpt_name")
        discription = request.POST.get("description")
        status = request.POST.get("Status")
        models.Department.objects.create(
            name=name,
            discription=discription,
            status=status,
        )
        messages.success(request, "Department added.")
        return redirect("Department_List")

    return render(request, "Department.html", {})

@login_required(login_url="Login")
def Department_List(request):
    search = request.GET.get("search", "").strip()
    data = models.Department.objects.all()
    if search:
        data = data.filter(Q(name__icontains=search) | Q(discription__icontains=search))
    return render(request, "Department_List.html", {"data": data, "search": search})

@login_required(login_url="Login")
def editdepartment(request, id):
    department = get_object_or_404(models.Department, id=id)
    if request.method == "POST":
        error = simple_form_error(request, ["Dpt_name", "description", "Status"])
        error = error or choice_error(request, "Status", ("True", "False"))
        if error:
            return show_form_error(request, error, "editdepartment", id)
        name = request.POST.get("Dpt_name")
        discription = request.POST.get("description")
        status = request.POST.get("Status") == "True"
        department.name = name
        department.discription = discription
        department.status = status
        department.save()
        messages.success(request, "Department updated.")
        return redirect("Department_List")

    return render(request, "editdepartment.html", {'department': department})

@require_POST
@login_required(login_url="Login")
def deletedepartment(request, id):
    Department = get_object_or_404(models.Department, id=id)
    try:
        Department.delete()
    except ProtectedError:
        messages.error(request, "Cannot delete department. Remove or reassign linked designations and employees first.")
    else:
        messages.success(request, "Department deleted.")

    return redirect("Department_List")  
@login_required(login_url="Login")
def Designation(request):
    if request.method == "POST":
        error = simple_form_error(request, ["Desig_name", "Discription", "Department", "Status"])
        error = error or choice_error(request, "Status", ("0", "1"))
        if error or not models.Department.objects.filter(id=request.POST.get("Department")).exists():
            return show_form_error(request, error or "Please select a valid department.", "Designation")
        name = request.POST.get("Desig_name")
        description = request.POST.get("Discription")
        department_id = request.POST.get("Department")
        status = request.POST.get("Status")
        models.Designation.objects.create(
            name=name,
            description=description,
            department_id=department_id,
            status=status,
        )
        messages.success(request, "Designation added.")
        return redirect("Designation_List")

    return render(request, "Designation.html", {'dep': models.Department.objects.all()})

@login_required(login_url="Login")
def Designation_List(request):
    search = request.GET.get("search", "").strip()
    data = models.Designation.objects.select_related("department")
    if search:
        data = data.filter(Q(name__icontains=search) | Q(department__name__icontains=search))
    return render(request, "Designation_List.html", {"data": data, "search": search})
@login_required(login_url="Login")
def editdesignation(request, id):
    designation = get_object_or_404(models.Designation, id=id)
    if request.method == "POST":
        error = simple_form_error(request, ["Desig_name", "Discription", "Department", "Status"])
        error = error or choice_error(request, "Status", ("0", "1"))
        if error or not models.Department.objects.filter(id=request.POST.get("Department")).exists():
            return show_form_error(request, error or "Please select a valid department.", "editdesignation", id)
        name = request.POST.get("Desig_name")
        description = request.POST.get("Discription")
        department_id = request.POST.get("Department")
        status = request.POST.get("Status")
        designation.name = name
        designation.description = description
        designation.department_id = department_id
        designation.status = status
        designation.save()
        messages.success(request, "Designation updated.")
        return redirect("Designation_List")

    return render(request, "editdesignation.html", {'designation': designation, 'dep': models.Department.objects.all()})

@require_POST
@login_required(login_url="Login")
def deletedesignation(request, id):
    designation = get_object_or_404(models.Designation, id=id)
    try:
        designation.delete()
    except ProtectedError:
        messages.error(request, "Cannot delete designation. Reassign linked employees first.")
    else:
        messages.success(request, "Designation deleted.")
    
    return redirect("Designation_List")  
@login_required(login_url="Login")
def Documents(request):
    if request.method == "POST":
        error = simple_form_error(request, ["D_name", "D_type", "D_number"])
        error = error or choice_error(request, "D_type", ("Adhar Card", "Pan Card", "PassPort", "Driving Licence", "Voter Id"))
        error = error or choice_error(request, "Status", ("True", "False"))
        if error or not request.FILES.get("DocumentFile") or not models.Employee.objects.filter(id=request.POST.get("D_name")).exists():
            return show_form_error(request, error or "Select an employee and document file.", "Documents")
        employee_id = request.POST.get("D_name")
        document_type = request.POST.get("D_type")
        document_number = request.POST.get("D_number")
        document_file = request.FILES.get("DocumentFile")
        status = request.POST.get("Status") == "True"
        models.EmployeeDocument.objects.create(
            employee_id=employee_id,
            document_type=document_type,
            document_number=document_number,
            document_file=document_file,
            status=status,
        )
        messages.success(request, "Document added.")
        return redirect("Documents_List")

    return render(request, "Documents.html", {'employees': models.Employee.objects.all()})

@login_required(login_url="Login")
def Documents_List(request):
    search = request.GET.get("search", "").strip()
    data = models.EmployeeDocument.objects.select_related("employee")
    if search:
        data = data.filter(
            Q(employee__first_name__icontains=search) | Q(employee__last_name__icontains=search)
            | Q(document_type__icontains=search) | Q(document_number__icontains=search)
        )
    return render(request, "Documents_List.html", {"data": data, "search": search})
@login_required(login_url="Login")
def editdocuments(request, id):
    documents = get_object_or_404(models.EmployeeDocument, id=id)
    if request.method == "POST":
        error = simple_form_error(request, ["D_name", "D_type", "D_number"])
        error = error or choice_error(request, "D_type", ("Adhar Card", "Pan Card", "PassPort", "Driving Licence", "Voter Id"))
        error = error or choice_error(request, "Status", ("True", "False"))
        if error or not models.Employee.objects.filter(id=request.POST.get("D_name")).exists():
            return show_form_error(request, error or "Please select a valid employee.", "editdocuments", id)
        employee_id = request.POST.get("D_name")
        document_type = request.POST.get("D_type")
        document_number = request.POST.get("D_number")
        document_file = request.FILES.get("DocumentFile")
        status = request.POST.get("Status") == "True"
        documents.employee_id = employee_id
        documents.document_type = document_type
        documents.document_number = document_number
        if document_file:
            documents.document_file = document_file
        documents.status = status
        documents.save()
        messages.success(request, "Document updated.")
        return redirect("Documents_List")

    return render(request, "editdocuments.html", {'documents': documents, 'employees': models.Employee.objects.all()})

@require_POST
@login_required(login_url="Login")
def deletedocuments(request, id):
    documents = get_object_or_404(models.EmployeeDocument, id=id)
    try:
        documents.delete()
    except ProtectedError:
        messages.error(request, "Cannot delete document. Remove linked records first.")
    else:
        messages.success(request, "Document deleted.")
    
    return redirect("Documents_List") 
@login_required(login_url="Login")
def Attendance(request):
    if request.method == "POST":
        error = simple_form_error(request, ["E_name", "date", "Status"], date_fields=["date"])
        error = error or choice_error(request, "Status", ("True", "False"))
        if error or not models.Employee.objects.filter(id=request.POST.get("E_name")).exists():
            return show_form_error(request, error or "Please select a valid employee.", "Attendance")
        check_in = request.POST.get("Check_in") or None
        check_out = request.POST.get("Check_out") or None
        if (check_in and not parse_time(check_in)) or (check_out and not parse_time(check_out)):
            return show_form_error(request, "Please enter valid check-in and check-out times.", "Attendance")
        if check_in and check_out and parse_time(check_out) <= parse_time(check_in):
            return show_form_error(request, "Check-out must be after check-in.", "Attendance")
        employee_id = request.POST.get("E_name")
        date = request.POST.get("date")
        if models.Attendance.objects.filter(employee_id=employee_id, date=date).exists():
            return show_form_error(request, "Attendance is already recorded for this employee and date.", "Attendance")
        status = request.POST.get("Status") == "True"
        models.Attendance.objects.create(
            employee_id=employee_id,
            date=date,
            check_in=check_in,
            check_out=check_out,
            status=status,
        )
        messages.success(request, "Attendance added.")
        return redirect("Attendance_List")

    return render(request, "Attendance.html", {'employees': models.Employee.objects.all()})

@login_required(login_url="Login")
def Attendance_List(request):
    search = request.GET.get("search", "").strip()
    today = timezone.localdate()
    view = request.GET.get("view", "today")
    if view == "month":
        month_date = parse_date(request.GET.get("month", "") + "-01") if request.GET.get("month") else today.replace(day=1)
        if not month_date:
            month_date = today.replace(day=1)
        month_start = month_date.replace(day=1)
        month_days = [month_start.replace(day=day) for day in range(1, calendar.monthrange(month_start.year, month_start.month)[1] + 1)]
        next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        previous_month = month_start - timedelta(days=1)

        employees = models.Employee.objects.order_by("first_name", "last_name")
        selected_employee = None
        employee_id = request.GET.get("employee", "")
        if employee_id.isdigit():
            selected_employee = employees.filter(id=employee_id).first()
        if selected_employee:
            employees = employees.filter(id=selected_employee.id)

        attendance_records = models.Attendance.objects.filter(
            date__year=month_start.year, date__month=month_start.month
        ).select_related("employee")
        approved_leaves = models.Leave.objects.filter(
            status="Approved", start_date__lte=month_days[-1], end_date__gte=month_start
        ).select_related("employee")
        attendance_by_employee = {}
        for record in attendance_records:
            attendance_by_employee[(record.employee_id, record.date)] = record
        leaves_by_employee = {}
        for leave in approved_leaves:
            for day in month_days:
                if leave.start_date <= day <= leave.end_date:
                    leaves_by_employee[(leave.employee_id, day)] = True

        chart_rows = []
        totals = {"present": 0, "absent": 0, "leave": 0}
        for employee in employees:
            cells = []
            row = {"employee": employee, "present": 0, "absent": 0, "leave": 0}
            for day in month_days:
                record = attendance_by_employee.get((employee.id, day))
                if record:
                    status = "present" if record.status else "absent"
                    if record.status:
                        row["present"] += 1
                    else:
                        row["absent"] += 1
                    cells.append({"day": day, "status": status, "record": record})
                elif leaves_by_employee.get((employee.id, day)):
                    row["leave"] += 1
                    cells.append({"day": day, "status": "leave", "record": None})
                else:
                    cells.append({"day": day, "status": "", "record": None})
            totals["present"] += row["present"]
            totals["absent"] += row["absent"]
            totals["leave"] += row["leave"]
            row["cells"] = cells
            chart_rows.append(row)

        return render(request, "Attendance_List.html", {
            "view": "month", "month_days": month_days, "chart_rows": chart_rows,
            "month_start": month_start, "month_label": month_start.strftime("%B %Y"),
            "previous_month": previous_month.strftime("%Y-%m"),
            "next_month": next_month.strftime("%Y-%m"), "selected_employee": selected_employee,
            "employees": models.Employee.objects.order_by("first_name", "last_name"), "totals": totals,
        })

    data = models.Attendance.objects.filter(date=today).select_related("employee")
    if search:
        data = data.filter(
            Q(employee__first_name__icontains=search) | Q(employee__last_name__icontains=search)
        )
    return render(request, "Attendance_List.html", {"data": data, "search": search, "today": today})

@login_required(login_url="Login")
def editattendance(request, id):
    attendance = get_object_or_404(models.Attendance, id=id)
    if request.method == "POST":
        error = simple_form_error(request, ["E_name", "date", "Status"], date_fields=["date"])
        error = error or choice_error(request, "Status", ("True", "False"))
        if error or not models.Employee.objects.filter(id=request.POST.get("E_name")).exists():
            return show_form_error(request, error or "Please select a valid employee.", "editattendance", id)
        check_in = request.POST.get("Check_in") or None
        check_out = request.POST.get("Check_out") or None
        if (check_in and not parse_time(check_in)) or (check_out and not parse_time(check_out)):
            return show_form_error(request, "Please enter valid check-in and check-out times.", "editattendance", id)
        if check_in and check_out and parse_time(check_out) <= parse_time(check_in):
            return show_form_error(request, "Check-out must be after check-in.", "editattendance", id)
        employee_id = request.POST.get("E_name")
        date = request.POST.get("date")
        if models.Attendance.objects.filter(employee_id=employee_id, date=date).exclude(id=attendance.id).exists():
            return show_form_error(request, "Attendance is already recorded for this employee and date.", "editattendance", id)
        status = request.POST.get("Status")
        attendance.employee_id = employee_id
        attendance.date = date
        attendance.check_in = check_in
        attendance.check_out = check_out
        attendance.status = status
        attendance.save()
        messages.success(request, "Attendance updated.")
        return redirect("Attendance_List")

    return render(request, "editattendance.html", {'attendance': attendance, 'employees': models.Employee.objects.all()})

@require_POST
@login_required(login_url="Login")
def deleteattendance(request, id):
    attendance = get_object_or_404(models.Attendance, id=id)
    try:
        attendance.delete()
    except ProtectedError:
        messages.error(request, "Cannot delete attendance. Remove linked records first.")
    else:
        messages.success(request, "Attendance deleted.")
    
    return redirect("Attendance_List") 
@login_required(login_url="Login")
def Leave(request):
    if request.method == "POST":
        error = simple_form_error(request, ["Name", "L_Type", "S_Date", "E_date", "Reason", "Status"], date_fields=["S_Date", "E_date"])
        error = error or choice_error(request, "L_Type", ("Casual LeaveType", "Sick Leave", "Paid Leave", "Unpaid Leave", "Half Day Leave"))
        error = error or choice_error(request, "Status", ("Pending", "Approved", "Denied"))
        start_date = parse_date(request.POST.get("S_Date", ""))
        end_date = parse_date(request.POST.get("E_date", ""))
        if error or not models.Employee.objects.filter(id=request.POST.get("Name")).exists():
            return show_form_error(request, error or "Please select a valid employee.", "Leave")
        if end_date < start_date:
            return show_form_error(request, "End date must be the same as or after the start date.", "Leave")
        employee_id = request.POST.get("Name")
        leave_type = request.POST.get("L_Type")
        start_date = request.POST.get("S_Date")
        end_date = request.POST.get("E_date")
        reason = request.POST.get("Reason")
        status = request.POST.get("Status")
        models.Leave.objects.create(
            employee_id=employee_id,
            leave_type=leave_type,
            start_date=start_date,
            end_date=end_date,
            reason=reason,
            status=status,
        )
        messages.success(request, "Leave added.")
        return redirect("Leave_List")

    return render(request, "Leave.html", {'employees': models.Employee.objects.all()})

@login_required(login_url="Login")
def Leave_List(request):
    search = request.GET.get("search", "").strip()
    data = models.Leave.objects.select_related("employee")
    if search:
        data = data.filter(
            Q(employee__first_name__icontains=search) | Q(employee__last_name__icontains=search)
            | Q(leave_type__icontains=search) | Q(status__icontains=search)
        )
    return render(request, "Leave_List.html", {"data": data, "search": search})
@login_required(login_url="Login")
def editleave(request, id):
    leave = get_object_or_404(models.Leave, id=id)
    if request.method == "POST":
        error = simple_form_error(request, ["Name", "L_Type", "S_Date", "E_date", "Reason", "Status"], date_fields=["S_Date", "E_date"])
        error = error or choice_error(request, "L_Type", ("Casual LeaveType", "Sick Leave", "Paid Leave", "Unpaid Leave", "Half Day Leave"))
        error = error or choice_error(request, "Status", ("Pending", "Approved", "Denied"))
        start_date = parse_date(request.POST.get("S_Date", ""))
        end_date = parse_date(request.POST.get("E_date", ""))
        if error or not models.Employee.objects.filter(id=request.POST.get("Name")).exists():
            return show_form_error(request, error or "Please select a valid employee.", "editleave", id)
        if end_date < start_date:
            return show_form_error(request, "End date must be the same as or after the start date.", "editleave", id)
        employee_id = request.POST.get("Name")
        leave_type = request.POST.get("L_Type")
        start_date = request.POST.get("S_Date")
        end_date = request.POST.get("E_date")
        reason = request.POST.get("Reason")
        status = request.POST.get("Status")
        leave.employee_id = employee_id
        leave.leave_type = leave_type
        leave.start_date = start_date
        leave.end_date = end_date
        leave.reason = reason
        leave.status = status
        leave.save()
        messages.success(request, "Leave updated.")
        return redirect("Leave_List")

    return render(request, "editleave.html", {'leave': leave, 'employees': models.Employee.objects.all()})

@require_POST
@login_required(login_url="Login")
def deleteleave(request, id):
    leave = get_object_or_404(models.Leave, id=id)
    try:
        leave.delete()
    except ProtectedError:
        messages.error(request, "Cannot delete leave. Remove linked records first.")
    else:
        messages.success(request, "Leave deleted.")
    
    return redirect("Leave_List") 
@login_required(login_url="Login")
def Salary(request):
    if request.method == "POST":
        error = salary_form_error(request)
        if error:
            return show_form_error(request, error, "Salary")
        employee_id = get_object_or_404(models.Employee, pk=request.POST.get("Name")).pk
        month = request.POST.get("Month")
        basic_salary = Decimal(request.POST.get("Basic_Salary") or "0")
        allowance = Decimal(request.POST.get("Allowance") or "0")
        deduction = Decimal(request.POST.get("Deduction") or "0")
        payment_date = request.POST.get("P_Date") or None
        payment_status = request.POST.get("PaymentStatus")
        net_salary = basic_salary + allowance - deduction
        models.Salary.objects.create(
            employee_id=employee_id,
            month=month,
            basic_salary=basic_salary,
            allowance=allowance,
            deduction=deduction,
            payment_date=payment_date,
            payment_status=payment_status,
            net_salary=net_salary,
        )
        messages.success(request, "Salary added.")
        return redirect("Salary_List")

    return render(request, "Salary.html", {'employees': models.Employee.objects.all()})

@login_required(login_url="Login")
def Salary_List(request):
    search = request.GET.get("search", "").strip()
    data = models.Salary.objects.select_related("employee")
    if search:
        data = data.filter(
            Q(employee__first_name__icontains=search) | Q(employee__last_name__icontains=search)
            | Q(month__icontains=search) | Q(payment_status__icontains=search)
        )
    return render(request, "Salary_List.html", {"data": data, "search": search})


@login_required(login_url="Login")
def Salary_Slip(request, id):
    salary = get_object_or_404(
        models.Salary.objects.select_related("employee", "employee__department", "employee__designation"),
        id=id
    )
    gross_salary = salary.basic_salary + salary.allowance
    return render(request, "Salary_Slip.html", {"salary": salary, "gross_salary": gross_salary})

@login_required(login_url="Login")
def editsalary(request, id):
    salary = get_object_or_404(models.Salary, id=id)
    if request.method == "POST":
        error = salary_form_error(request, salary.id)
        if error:
            return show_form_error(request, error, "editsalary", id)
        employee_id = get_object_or_404(models.Employee, pk=request.POST.get("Name")).pk
        month = request.POST.get("Month")
        basic_salary = Decimal(request.POST.get("Basic_Salary") or "0")
        allowance = Decimal(request.POST.get("Allowance") or "0")
        deduction = Decimal(request.POST.get("Deduction") or "0")
        payment_date = request.POST.get("P_Date") or None
        payment_status = request.POST.get("PaymentStatus")
        net_salary = basic_salary + allowance - deduction
        salary.employee_id = employee_id
        salary.month = month
        salary.basic_salary = basic_salary
        salary.allowance = allowance
        salary.deduction = deduction
        salary.payment_date = payment_date
        salary.payment_status = payment_status
        salary.net_salary = net_salary
        salary.save()
        messages.success(request, "Salary updated.")
        return redirect("Salary_List")

    return render(request, "editsalary.html", {'salary': salary, 'employees': models.Employee.objects.all()})

@require_POST
@login_required(login_url="Login")
def deletesalary(request, id):
    salary = get_object_or_404(models.Salary, id=id)
    try:
        salary.delete()
    except ProtectedError:
        messages.error(request, "Cannot delete salary. Remove linked records first.")
    else:
        messages.success(request, "Salary deleted.")
    
    return redirect("Salary_List")


def Login(request):
    if request.user.is_authenticated and request.user.is_staff:
        return redirect("home")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("passkey", "")
        user = authenticate(request, username=username, password=password)
        if user and user.is_staff:
            auth_login(request, user)
            return redirect("home")

        return render(request, "Login.html", {
            "error": "Invalid username or password, or this account does not have staff access.",
        })

    return render(request,"Login.html")


@require_POST
@login_required(login_url="Login")
def Logout(request):
    logout(request)
    return redirect("Login")

def attendance_Sub(request):
    if request.method == "POST":
        employee = request.POST.get("employee_id", "").strip()
        passkey = request.POST.get("passkey", "").strip()

        user = models.Employee.objects.filter(
            email__iexact=employee,
            phone=passkey,
            status=True,
        ).first()

        if user:
            now = timezone.localtime()
            attendance = models.Attendance.objects.filter(employee=user, date=now.date()).first()
            if attendance is None:
                models.Attendance.objects.create(
                    employee=user,
                    date=now.date(),
                    check_in=now.time(),
                    status=True,
                )
                messages.success(request, "Checked in successfully.")
            elif attendance.check_in is None:
                attendance.check_in = now.time()
                attendance.status = True
                attendance.save()
                messages.success(request, "Checked in successfully.")
            elif attendance.check_out is None:
                attendance.check_out = now.time()
                attendance.save()
                messages.success(request, "Checked out successfully.")
            else:
                messages.error(request, "Your attendance is already complete for today.")
            return redirect("attendance_Sub")

        return render(
            request,
            "attendance_Sub.html",
            {"error": "Invalid email id and passkey"}
        )

    return render(request, "attendance_Sub.html")
