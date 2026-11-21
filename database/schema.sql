-- EVGrid schema (MySQL 8 / MariaDB 10.5+). Run: mysql -u root -p < database/schema.sql
DROP DATABASE IF EXISTS evgrid;
CREATE DATABASE evgrid CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE evgrid;

-- 1. Users: customers and administrators
CREATE TABLE Users (
    user_id       INT AUTO_INCREMENT PRIMARY KEY,
    full_name     VARCHAR(100) NOT NULL,
    email         VARCHAR(120) NOT NULL UNIQUE,
    phone         VARCHAR(15)  NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('USER','ADMIN') NOT NULL DEFAULT 'USER',
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. Vehicles: owned by one user
CREATE TABLE Vehicles (
    vehicle_id      INT AUTO_INCREMENT PRIMARY KEY,
    user_id         INT NOT NULL,
    vehicle_name    VARCHAR(80) NOT NULL,
    vehicle_model   VARCHAR(80) NOT NULL,
    registration_no VARCHAR(20) NOT NULL UNIQUE,
    vehicle_type    ENUM('Car','Bike','Scooter','Bus','Other') NOT NULL DEFAULT 'Car',
    CONSTRAINT fk_vehicle_user FOREIGN KEY (user_id) REFERENCES Users(user_id)
        ON DELETE CASCADE,
    INDEX idx_vehicle_user (user_id)
) ENGINE=InnoDB;

-- 3. Stations (charger counts are derived from Chargers, not stored)
CREATE TABLE Stations (
    station_id   INT AUTO_INCREMENT PRIMARY KEY,
    station_name VARCHAR(100) NOT NULL,
    address      VARCHAR(200) NOT NULL,
    city         VARCHAR(60)  NOT NULL,
    status       ENUM('Active','Inactive','Maintenance') NOT NULL DEFAULT 'Active',
    UNIQUE KEY uq_station (station_name, city),
    INDEX idx_station_city (city)
) ENGINE=InnoDB;

-- 4. Chargers belong to one station
CREATE TABLE Chargers (
    charger_id   INT AUTO_INCREMENT PRIMARY KEY,
    station_id   INT NOT NULL,
    charger_code VARCHAR(20) NOT NULL,
    charger_type ENUM('AC','DC Fast') NOT NULL DEFAULT 'AC',
    power_kw     DECIMAL(6,2) NOT NULL,
    status       ENUM('Available','Occupied','Maintenance','Inactive') NOT NULL DEFAULT 'Available',
    CONSTRAINT fk_charger_station FOREIGN KEY (station_id) REFERENCES Stations(station_id)
        ON DELETE RESTRICT,
    CONSTRAINT chk_power CHECK (power_kw > 0),
    UNIQUE KEY uq_charger_code (station_id, charger_code),
    INDEX idx_charger_status (status)
) ENGINE=InnoDB;

-- 5. Tariffs: a price change creates a NEW row so old bills stay consistent
CREATE TABLE Tariffs (
    tariff_id     INT AUTO_INCREMENT PRIMARY KEY,
    tariff_name   VARCHAR(80) NOT NULL,
    price_per_kwh DECIMAL(8,2) NOT NULL,
    is_active     TINYINT(1) NOT NULL DEFAULT 0,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_price CHECK (price_per_kwh > 0)
) ENGINE=InnoDB;

-- 6. Reservations
CREATE TABLE Reservations (
    reservation_id   INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT NOT NULL,
    vehicle_id       INT NOT NULL,
    charger_id       INT NOT NULL,
    reservation_date DATE NOT NULL,
    start_time       TIME NOT NULL,
    end_time         TIME NOT NULL,
    status           ENUM('Pending','Confirmed','Cancelled','Completed') NOT NULL DEFAULT 'Pending',
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_res_user    FOREIGN KEY (user_id)    REFERENCES Users(user_id)       ON DELETE RESTRICT,
    CONSTRAINT fk_res_vehicle FOREIGN KEY (vehicle_id) REFERENCES Vehicles(vehicle_id) ON DELETE RESTRICT,
    CONSTRAINT fk_res_charger FOREIGN KEY (charger_id) REFERENCES Chargers(charger_id) ON DELETE RESTRICT,
    CONSTRAINT chk_res_time CHECK (end_time > start_time),
    INDEX idx_res_slot (charger_id, reservation_date, status),
    INDEX idx_res_user (user_id)
) ENGINE=InnoDB;

-- 7. Charging sessions: at most one per reservation; keeps the tariff used
CREATE TABLE Charging_Sessions (
    session_id     INT AUTO_INCREMENT PRIMARY KEY,
    reservation_id INT NOT NULL UNIQUE,
    tariff_id      INT NOT NULL,
    start_time     DATETIME NOT NULL,
    end_time       DATETIME NULL,
    energy_kwh     DECIMAL(8,2) NULL,
    status         ENUM('In Progress','Completed') NOT NULL DEFAULT 'In Progress',
    CONSTRAINT fk_sess_res    FOREIGN KEY (reservation_id) REFERENCES Reservations(reservation_id) ON DELETE RESTRICT,
    CONSTRAINT fk_sess_tariff FOREIGN KEY (tariff_id)      REFERENCES Tariffs(tariff_id)           ON DELETE RESTRICT,
    CONSTRAINT chk_energy CHECK (energy_kwh IS NULL OR energy_kwh > 0),
    INDEX idx_sess_start (start_time)
) ENGINE=InnoDB;

-- 8. Bills: exactly one per session
CREATE TABLE Bills (
    bill_id      INT AUTO_INCREMENT PRIMARY KEY,
    session_id   INT NOT NULL UNIQUE,
    total_amount DECIMAL(10,2) NOT NULL,
    bill_status  ENUM('Unpaid','Paid') NOT NULL DEFAULT 'Unpaid',
    generated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_bill_session FOREIGN KEY (session_id) REFERENCES Charging_Sessions(session_id) ON DELETE RESTRICT,
    CONSTRAINT chk_total CHECK (total_amount >= 0)
) ENGINE=InnoDB;

-- 9. Payments: several attempts per bill, but only ONE successful (enforced by the DB)
CREATE TABLE Payments (
    payment_id     INT AUTO_INCREMENT PRIMARY KEY,
    bill_id        INT NOT NULL,
    amount         DECIMAL(10,2) NOT NULL,
    method         ENUM('UPI','Card','Net Banking') NOT NULL,
    payment_status ENUM('Success','Failed') NOT NULL,
    paid_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    success_bill_id INT GENERATED ALWAYS AS (CASE WHEN payment_status = 'Success' THEN bill_id ELSE NULL END) STORED,
    CONSTRAINT fk_pay_bill FOREIGN KEY (bill_id) REFERENCES Bills(bill_id) ON DELETE RESTRICT,
    UNIQUE KEY uq_one_success (success_bill_id),
    INDEX idx_pay_bill (bill_id)
) ENGINE=InnoDB;

-- 10. Maintenance records
CREATE TABLE Maintenance_Records (
    maintenance_id   INT AUTO_INCREMENT PRIMARY KEY,
    charger_id       INT NOT NULL,
    description      VARCHAR(300) NOT NULL,
    maintenance_date DATE NOT NULL,
    status           ENUM('Pending','In Progress','Completed') NOT NULL DEFAULT 'Pending',
    CONSTRAINT fk_maint_charger FOREIGN KEY (charger_id) REFERENCES Chargers(charger_id) ON DELETE RESTRICT,
    INDEX idx_maint_charger (charger_id, status)
) ENGINE=InnoDB;
