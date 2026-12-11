-- =====================================================================
-- Sales Portal (Member 5) - database schema
-- Run in MySQL Workbench. Safe to run more than once.
-- Uses the same database (dreamhomes) as the login/registration module,
-- and every table starts with "sales_" so it never clashes with others.
-- =====================================================================
CREATE DATABASE IF NOT EXISTS dreamhomes CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE dreamhomes;

-- The auth module owns the users table. This is created only if it does not exist yet
-- (standalone testing). If your users table already exists WITHOUT a role column, run:
--   ALTER TABLE users ADD COLUMN role VARCHAR(30) NOT NULL DEFAULT 'Customer';
CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(190) NOT NULL UNIQUE,
  mobile VARCHAR(20) NULL,
  city VARCHAR(80) NULL,
  role VARCHAR(30) NOT NULL DEFAULT 'Customer',
  password_hash VARCHAR(255) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- If the main application already created users, add/normalize only the
-- columns required by this module. Existing user accounts are preserved.
SET @has_role = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'role'
);
SET @sql = IF(@has_role = 0,
  'ALTER TABLE users ADD COLUMN role VARCHAR(30) NOT NULL DEFAULT ''Customer''',
  'ALTER TABLE users MODIFY COLUMN role VARCHAR(30) NOT NULL DEFAULT ''Customer'''
);
PREPARE sales_stmt FROM @sql;
EXECUTE sales_stmt;
DEALLOCATE PREPARE sales_stmt;

SET @has_mobile = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'mobile'
);
SET @sql = IF(@has_mobile = 0,
  'ALTER TABLE users ADD COLUMN mobile VARCHAR(20) NULL',
  'SELECT 1'
);
PREPARE sales_stmt FROM @sql;
EXECUTE sales_stmt;
DEALLOCATE PREPARE sales_stmt;

SET @has_city = (
  SELECT COUNT(*) FROM information_schema.COLUMNS
  WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' AND COLUMN_NAME = 'city'
);
SET @sql = IF(@has_city = 0,
  'ALTER TABLE users ADD COLUMN city VARCHAR(80) NULL',
  'SELECT 1'
);
PREPARE sales_stmt FROM @sql;
EXECUTE sales_stmt;
DEALLOCATE PREPARE sales_stmt;

-- Lead management
CREATE TABLE IF NOT EXISTS sales_leads (
  id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(190) NULL,
  phone VARCHAR(20) NOT NULL,
  city VARCHAR(80) NULL,
  source VARCHAR(40) NOT NULL DEFAULT 'Website',
  status VARCHAR(20) NOT NULL DEFAULT 'New',
  priority VARCHAR(10) NOT NULL DEFAULT 'Warm',
  budget DECIMAL(14,2) NULL,
  property_interest VARCHAR(180) NULL,
  notes TEXT NULL,
  assigned_to INT NULL,
  created_by INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_leads_status (status),
  INDEX idx_leads_assigned (assigned_to),
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL
);

-- Customer enquiries
CREATE TABLE IF NOT EXISTS sales_enquiries (
  id INT AUTO_INCREMENT PRIMARY KEY,
  customer_name VARCHAR(120) NOT NULL,
  email VARCHAR(190) NULL,
  phone VARCHAR(20) NOT NULL,
  property_interest VARCHAR(180) NULL,
  message TEXT NULL,
  source VARCHAR(40) NOT NULL DEFAULT 'Website',
  status VARCHAR(20) NOT NULL DEFAULT 'New',
  lead_id INT NULL,
  assigned_to INT NULL,
  created_by INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (lead_id) REFERENCES sales_leads(id) ON DELETE SET NULL,
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL
);

-- Follow-up management
CREATE TABLE IF NOT EXISTS sales_followups (
  id INT AUTO_INCREMENT PRIMARY KEY,
  lead_id INT NOT NULL,
  due_at DATETIME NOT NULL,
  type VARCHAR(20) NOT NULL DEFAULT 'Call',
  notes TEXT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'Pending',
  completed_at DATETIME NULL,
  assigned_to INT NULL,
  created_by INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_followups_due (due_at),
  FOREIGN KEY (lead_id) REFERENCES sales_leads(id) ON DELETE CASCADE,
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL
);

-- Site visit scheduling
CREATE TABLE IF NOT EXISTS sales_site_visits (
  id INT AUTO_INCREMENT PRIMARY KEY,
  lead_id INT NOT NULL,
  property_title VARCHAR(180) NOT NULL,
  visit_at DATETIME NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'Scheduled',
  feedback TEXT NULL,
  assigned_to INT NULL,
  created_by INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_visits_at (visit_at),
  FOREIGN KEY (lead_id) REFERENCES sales_leads(id) ON DELETE CASCADE,
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL
);

-- Quotations
CREATE TABLE IF NOT EXISTS sales_quotations (
  id INT AUTO_INCREMENT PRIMARY KEY,
  quote_no VARCHAR(20) NULL UNIQUE,
  lead_id INT NOT NULL,
  property_title VARCHAR(180) NOT NULL,
  base_price DECIMAL(14,2) NOT NULL,
  discount DECIMAL(14,2) NOT NULL DEFAULT 0,
  gst_percent DECIMAL(5,2) NOT NULL DEFAULT 5,
  total_amount DECIMAL(14,2) NOT NULL,
  valid_until DATE NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'Draft',
  notes TEXT NULL,
  assigned_to INT NULL,
  created_by INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (lead_id) REFERENCES sales_leads(id) ON DELETE CASCADE,
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL
);

-- Booking requests (approved by the Sales Manager)
CREATE TABLE IF NOT EXISTS sales_bookings (
  id INT AUTO_INCREMENT PRIMARY KEY,
  booking_no VARCHAR(20) NULL UNIQUE,
  lead_id INT NOT NULL,
  quotation_id INT NULL,
  property_title VARCHAR(180) NOT NULL,
  unit_no VARCHAR(40) NULL,
  booking_amount DECIMAL(14,2) NOT NULL,
  payment_mode VARCHAR(20) NOT NULL DEFAULT 'Bank Transfer',
  status VARCHAR(20) NOT NULL DEFAULT 'Pending',
  remarks TEXT NULL,
  assigned_to INT NULL,
  created_by INT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (lead_id) REFERENCES sales_leads(id) ON DELETE CASCADE,
  FOREIGN KEY (quotation_id) REFERENCES sales_quotations(id) ON DELETE SET NULL,
  FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL
);
