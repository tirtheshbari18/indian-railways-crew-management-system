export type UserRole = "ADMIN" | "SUPERVISOR" | "CREW" | "AUDITOR";

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  employee_id: number | null;
}

export interface DemoAccountInfo {
  username: string;
  role: UserRole;
  full_name: string;
  description: string;
}

export interface Qualification {
  id: number;
  employee_id: number;
  qual_type: "TRACTION" | "ROUTE_LRD" | "MEDICAL_PME" | "SAFETY_REFRESHER" | "SIGNALLING";
  title: string;
  code: string;
  issued_at: string;
  expires_at: string;
  issuing_authority: string;
  notes: string | null;
  status: "VALID" | "EXPIRING_SOON" | "EXPIRED";
  days_remaining: number;
  created_at: string;
}

export interface Employee {
  id: number;
  employee_code: string;
  user_id: number | null;
  full_name: string;
  designation: string;
  crew_category: "LP" | "ALP" | "GUARD" | "CONTROLLER";
  base_lobby: string;
  division_code: string;
  traction_badge: string;
  medical_category: string;
  status: "ACTIVE" | "ON_LEAVE" | "TRAINING_HOLD" | "INACTIVE";
  phone: string | null;
  email: string | null;
  emergency_contact: string | null;
  pii_masked: boolean;
  date_of_joining: string | null;
  is_demo_record: boolean;
  expiring_qualifications_count: number;
  expired_qualifications_count: number;
  hours_last_14_days: number;
  rest_hours_since_last_duty: number | null;
  availability_flag: string;
}

export interface EmployeeDetail extends Employee {
  qualifications: Qualification[];
}

export interface RuleViolation {
  rule_code: string;
  rule_name: string;
  severity: "WARNING" | "BLOCK";
  message: string;
  actual_value: string | null;
  threshold_value: string | null;
  official_review_note: string;
}

export interface RuleValidationResult {
  is_allowed: boolean;
  has_warnings: boolean;
  has_blocks: boolean;
  warnings: RuleViolation[];
  blocks: RuleViolation[];
  disclaimer: string;
}

export interface DutyRoster {
  id: number;
  duty_code: string;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  crew_category: string;
  duty_type: "RUNNING" | "SHUNTING" | "STANDBY" | "STATION_DUTY" | "TRAINING";
  base_lobby: string;
  sign_on_station: string;
  sign_off_station: string;
  scheduled_start: string;
  scheduled_end: string;
  actual_sign_on: string | null;
  actual_sign_off: string | null;
  duration_hours: number;
  status: "SCHEDULED" | "SIGNED_ON" | "COMPLETED" | "CANCELLED";
  train_reference: string | null;
  notes: string | null;
  rule_warnings: RuleViolation[];
  override_reason: string | null;
  created_at: string;
}

export interface LeaveRequest {
  id: number;
  employee_id: number;
  employee_code: string;
  employee_name: string;
  base_lobby: string;
  leave_type: "CL" | "LAP" | "LHAP" | "SICK" | "TRAINING_LEAVE";
  start_date: string;
  end_date: string;
  days_count: number;
  reason: string;
  status: "PENDING" | "APPROVED" | "REJECTED" | "CANCELLED";
  review_notes: string | null;
  reviewed_at: string | null;
  created_at: string;
}

export interface RuleConfig {
  id: number;
  code: string;
  name: string;
  description: string;
  threshold_value: number;
  unit: string;
  severity: "WARNING" | "BLOCK";
  is_enabled: boolean;
  official_review_note: string;
  updated_at: string;
}

export interface LobbyAvailability {
  base_lobby: string;
  total_crew: number;
  available_crew: number;
  signed_on_crew: number;
  on_leave_crew: number;
  training_hold_crew: number;
}

export interface DashboardSummary {
  total_employees: number;
  active_employees: number;
  signed_on_duties: number;
  scheduled_duties_next_48h: number;
  pending_leave_requests: number;
  expiring_qualifications: number;
  expired_qualifications: number;
  duties_with_rule_warnings: number;
  lobby_breakdown: LobbyAvailability[];
  prototype_notice: string;
}

export interface CrewHoursReportRow {
  employee_id: number;
  employee_code: string;
  full_name: string;
  crew_category: string;
  base_lobby: string;
  completed_duties: number;
  scheduled_duties: number;
  total_duty_hours: number;
  hours_last_14_days: number;
  warning_duties_count: number;
}

export interface TrainingComplianceRow {
  employee_id: number;
  employee_code: string;
  full_name: string;
  base_lobby: string;
  qual_type: string;
  title: string;
  code: string;
  expires_at: string;
  status: "VALID" | "EXPIRING_SOON" | "EXPIRED";
  days_remaining: number;
}

export interface AuditLog {
  id: number;
  actor_id: number | null;
  actor_username: string;
  actor_role: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  summary: string;
  details_json: string | null;
  created_at: string;
}

export interface ImportResult {
  created_count: number;
  skipped_count: number;
  errors: string[];
}
