# 🍽️ Restaurant Management System

A full-stack web application built with Django and PostgreSQL that automates core restaurant operations across four distinct user roles.

---

## 📌 Overview

The Restaurant Management System (RMS) is a browser-based platform that handles order placement, table management, reservations, inventory tracking, staff management, and customer feedback — all through role-specific portals.

This project was built following a three-tier architecture (Client → Django Application Server → PostgreSQL Database) and developed using an Incremental and Iterative model.

---

## 👥 Team

| Name | Role |
|------|------|
| Areeba Arif | Team Lead, Backend Developer, Database Designer |
| Aqsa Zaib | Frontend Developer |

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python, Django |
| Frontend | HTML, CSS, JavaScript |
| Database | PostgreSQL |
| ORM | Django ORM |
| IDE | VS Code |

---

## ✨ Features

### 👤 User Roles
- **Customer** — Place orders, make reservations, submit feedback
- **Staff** — Manage tables, handle dine-in orders, update order status
- **Inventory Manager** — Track stock, perform inventory transactions, monitor restock levels
- **Admin** — Full system access: manage users, menu, inventory, reservations, and orders

### 🔧 Core Modules
- ✅ User authentication and role-based portal access
- ✅ Order placement, processing, and payment handling
- ✅ Table assignment and occupancy tracking
- ✅ Menu and category management
- ✅ Reservation creation and management
- ✅ Inventory monitoring and restocking
- ✅ Customer feedback submission
- ✅ Waiting list management
- ✅ Admin dashboard

---

## 🗄️ Database Schema

12+ relational entities including:

`User` · `StaffProfile` · `Table` · `MenuItem` · `MenuCategory` · `Order` · `OrderItem` · `Reservation` · `Feedback` · `WaitingListEntry` · `InventoryItem` · `InventoryTransaction`

---

## 🏗️ Architecture

```
Client (Browser)
      │  HTTP
      ▼
Application Server (Django)
  ├── views.py
  ├── models.py
  ├── forms.py
  ├── urls.py
  └── admin.py
      │  SQL via ORM
      ▼
Database Server (PostgreSQL)
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.x
- PostgreSQL
- pip

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/restaurant-management-system.git
cd restaurant-management-system

# Install dependencies
pip install -r requirements.txt

# Set up PostgreSQL database and update settings.py with your DB credentials

# Run migrations
python manage.py makemigrations
python manage.py migrate

# Create superuser (Admin)
python manage.py createsuperuser

# Start the server
python manage.py runserver
```

Then visit `http://127.0.0.1:8000` in your browser.

---

## 📐 Design Patterns Used

- **Three-Tier Architecture** — Separation of presentation, application, and data layers
- **Entity-Boundary-Control (EBC)** — Decoupled interface, business logic, and data
- **Incremental & Iterative Development** — Backend and frontend built and integrated in cycles

---

## 📚 Concepts Covered

- Full-stack web development with Django
- Relational database design and normalization
- Django ORM and database migrations
- Role-based access control
- MVC-style architecture
- Form handling and validation
- Admin panel configuration
