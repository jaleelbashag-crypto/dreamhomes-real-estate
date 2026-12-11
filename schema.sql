CREATE DATABASE IF NOT EXISTS real_estate_portal;
USE real_estate_portal;

-- 1. Unified Users Table (Customers & Brokers with Password Hash & Admin Approval)
CREATE TABLE IF NOT EXISTS users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    role ENUM('customer', 'broker') NOT NULL DEFAULT 'customer',
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(20) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    address TEXT,
    pan_aadhar VARCHAR(50),
    rera_license VARCHAR(50) NULL, -- Broker kosam matrame
    approval_status ENUM('Approved', 'Pending', 'Rejected') NOT NULL DEFAULT 'Approved',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Booked Properties & Status Table (Linked to Customer & Optional Broker)
CREATE TABLE IF NOT EXISTS bookings (
    booking_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    broker_id INT NULL,
    property_name VARCHAR(150) NOT NULL,
    unit_number VARCHAR(50) NOT NULL,
    location VARCHAR(100) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    broker_commission DECIMAL(12, 2) DEFAULT 0.00,
    booking_status ENUM('Booked', 'Under Verification', 'Registered', 'Cancelled') DEFAULT 'Booked',
    registration_status ENUM('Pending', 'Documents Verified', 'Completed') DEFAULT 'Pending',
    booking_date DATE NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (broker_id) REFERENCES users(user_id) ON DELETE SET NULL
);

-- 3. Payment Schedules & Receipts Table
CREATE TABLE IF NOT EXISTS payments (
    payment_id INT AUTO_INCREMENT PRIMARY KEY,
    booking_id INT NOT NULL,
    customer_id INT NOT NULL,
    installment_name VARCHAR(100) NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    due_date DATE NOT NULL,
    payment_status ENUM('Paid', 'Pending', 'Overdue') DEFAULT 'Pending',
    receipt_number VARCHAR(50) UNIQUE,
    paid_date DATE NULL,
    FOREIGN KEY (booking_id) REFERENCES bookings(booking_id) ON DELETE CASCADE,
    FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- 4. Customer Service Requests Table
CREATE TABLE IF NOT EXISTS service_requests (
    request_id INT AUTO_INCREMENT PRIMARY KEY,
    customer_id INT NOT NULL,
    category ENUM('Documentation', 'Payment Query', 'Site Visit', 'Property Maintenance', 'Other') NOT NULL,
    subject VARCHAR(150) NOT NULL,
    description TEXT NOT NULL,
    status ENUM('Open', 'In Progress', 'Resolved') DEFAULT 'Open',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES users(user_id) ON DELETE CASCADE
);