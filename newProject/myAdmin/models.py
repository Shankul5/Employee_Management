from django.db import models

class Department (models.Model):
    name=models.CharField(max_length=50)
    discription=models.TextField(max_length=50)
    status = models.BooleanField(default=True)
    created_at=models.DateTimeField(auto_now_add=True)
    updatedted_at=models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

    
class Designation(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)
    department = models.ForeignKey(Department,on_delete=models.PROTECT,related_name="designations",)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class Employee(models.Model):
    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50, blank=True)
    email = models.CharField(max_length=100, unique=True)
    phone = models.CharField(max_length=15)
    gender = models.CharField(max_length=20)
    date_of_birth = models.DateField()
    marital_status = models.CharField(max_length=20)
    department = models.ForeignKey(Department,on_delete=models.PROTECT,related_name="employees",)
    designation = models.ForeignKey(Designation,on_delete=models.PROTECT,related_name="employees",)
    joining_date = models.DateField()
    salary = models.DecimalField(max_digits=10, decimal_places=2)
    address = models.TextField()
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    pincode = models.CharField(max_length=10)
    profile_image = models.ImageField(upload_to='employees/',blank=True,null=True)
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.first_name} {self.last_name}".strip()      


class EmployeeDocument(models.Model):
    employee = models.ForeignKey(Employee,on_delete=models.PROTECT,related_name="documents",)
    document_type = models.CharField(max_length=50)
    document_number = models.CharField(max_length=100)
    document_file = models.FileField(upload_to='employee_documents/')
    status = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee} - {self.document_type}"

class Attendance(models.Model):
    employee = models.ForeignKey(Employee,on_delete=models.PROTECT,related_name="attendances",)
    date = models.DateField()
    status = models.BooleanField(default=True)    
    check_in = models.TimeField(blank=True, null=True)
    check_out = models.TimeField(blank=True, null=True)
    remarks = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee} - {self.date}"


class Leave(models.Model):
    STATUS_CHOICES = [
        ("Pending", "Pending"),
        ("Approved", "Approved"),
        ("Denied", "Denied"),
    ]
    employee = models.ForeignKey(Employee,on_delete=models.PROTECT,related_name="leaves",)
    leave_type = models.CharField(max_length=50)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default="Pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee} - {self.leave_type}"


class Salary(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.PROTECT, related_name="salaries")
    month = models.CharField(max_length=7)
    basic_salary = models.DecimalField(max_digits=10,decimal_places=2)
    allowance = models.DecimalField(max_digits=10,decimal_places=2,default=0)
    deduction = models.DecimalField(max_digits=10,decimal_places=2,default=0)
    net_salary = models.DecimalField(max_digits=10,decimal_places=2)
    payment_status = models.CharField(max_length=20,default='Pending')
    payment_date = models.DateField(blank=True,null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.employee} - {self.month}"
