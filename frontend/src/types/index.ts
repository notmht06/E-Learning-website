/**
 * Domain TypeScript models and interfaces aligned with backend FastAPI schemas.
 */

export interface User {
  id: string;
  full_name: string;
  phone: string;
  email?: string;
  role: 'student' | 'admin';
  wallet_balance: string;
  enrolled_courses_count: number;
  enrolled_course_ids?: string[];
  access_token?: string;
  avatar_url?: string;
  is_comment_banned?: boolean;
}

export interface RegisterInitResponse {
  success: boolean;
  otp_required: boolean;
  registration_token: string;
  phone: string;
  expires_in_seconds: number;
  message: string;
  mock_code?: string;
}

export interface PaymentVerifyResponse {
  success: boolean;
  status?: 'paid' | 'failed' | 'needs_reconciliation' | 'verifying' | 'pending';
  reference_id: string;
  amount: number;
  order_id: string;
  card_mask: string;
  paid_at: string;
  message?: string;
  needs_refund?: boolean;
}

export interface CourseReview {
  id: string;
  course_id: string;
  course_title?: string;
  user_name: string;
  user_avatar?: string;
  rating: number;
  comment: string;
  created_at?: string;
}

export interface AdminCourseReview extends CourseReview {
  user_id: string;
  user_phone?: string;
  is_user_banned?: boolean;
}

export interface CourseReviewsSummary {
  course_id: string;
  average_rating: number;
  total_reviews: number;
  rating_distribution: Record<string, number>;
  reviews: CourseReview[];
  user_review?: CourseReview | null;
  can_review: boolean;
  is_enrolled: boolean;
  is_comment_banned: boolean;
}

export interface CourseEnrollmentResponse {
  success: boolean;
  message: string;
  enrollment_id?: string;
  course_id: string;
  enrolled_at?: string;
  status?: string;
}

export interface Chapter {
  id: number;
  title: string;
  duration: string;
  duration_sec: number;
  is_preview: boolean;
  audio_stream_url: string;
  video_stream_url?: string;
  media_type?: 'audio' | 'video';
}

export interface Course {
  id: string;
  title: string;
  slug: string;
  instructor: string;
  level: string;
  hours: string;
  sessions_count: number;
  rating: number;
  students_count: number;
  original_price: string;
  original_price_tomans?: number;
  price_tomans?: number;
  price: string;
  discount_percent: number;
  badge: string;
  thumbnail: string;
  description: string;
  tags: string[];
  syllabus: Chapter[];
  media_type?: 'audio' | 'video';
  course_type?: 'online' | 'offline' | 'hybrid';
  capacity?: number;
  enrolled_count?: number;
  has_live_room?: boolean;
  schedule?: string;
}

export interface BookChapterTOC {
  id: number;
  title: string;
  page_number: number;
}

export interface SamplePageSpread {
  page_number: number;
  title: string;
  excerpt: string;
  is_locked: boolean;
}

export interface BookDetail {
  id: string;
  title: string;
  subtitle: string;
  author: string;
  publisher: string;
  print_edition: string;
  pages_count: number;
  isbn: string;
  price: string;
  physical_price: string;
  price_tomans?: number;
  physical_price_tomans?: number;
  format: string;
  cover_image: string;
  sample_pdf_url: string;
  fidibo_reader_url: string;
  synopsis: string;
  table_of_contents: BookChapterTOC[];
  sample_reading: SamplePageSpread[];
}

export interface DRMTokenData {
  token: string;
  expires_in_seconds: number;
  forensic_watermark: string;
  stream_url: string;
}

export interface CartItem {
  item_id: string;
  item_type: 'course' | 'book_digital' | 'book_physical' | 'book_print';
  title: string;
  price: number;
  quantity: number;
  cover_image?: string;
}

export interface CartState {
  items: CartItem[];
  items_count: number;
  subtotal: number;
  discount: number;
  total: number;
}

export interface CouponValidation {
  code: string;
  valid: boolean;
  discount_percent: number;
  discount_amount: number;
  final_total: number;
  message: string;
}

export interface OrderSummary {
  order_id: string;
  user_id?: string | null;
  tracking_number: string;
  status: string;
  total_amount: number;
  items_count: number;
  created_at: string;
  postal_barcode_24digit?: string;
}

export interface OrderDetailItem {
  id: string;
  order_id: string;
  item_id: string;
  item_type: string;
  title: string;
  price: number;
  quantity: number;
  cover_image?: string | null;
}

export interface OrderDetail {
  order_id: string;
  user_id?: string | null;
  tracking_number: string;
  status: string;
  total_amount: number;
  items_count: number;
  created_at?: string | null;
  postal_barcode_24digit?: string | null;
  shipping_address?: string | null;
  postal_code?: string | null;
  recipient_name?: string | null;
  recipient_phone?: string | null;
  coupon_code?: string | null;
  discount_amount: number;
  items: OrderDetailItem[];
}

export interface StudyNote {
  id: string;
  user_id: string;
  course_id: string;
  chapter_id: number;
  title: string;
  content: string;
  timestamp_sec: number;
  created_at: string;
}

export interface QADiscussion {
  id: string;
  course_id: string;
  chapter_id?: number;
  user_id?: string;
  user_name: string;
  title: string;
  question_text: string;
  answer_text?: string;
  is_resolved?: boolean;
  is_answered?: boolean;
  created_at: string;
  answered_at?: string;
}

export interface TimeSeriesPoint {
  id: string;
  label: string;
  value: number;
}

export interface AdminKPIAnalytics {
  total_students: number;
  total_revenue_tomans: string;
  total_revenue_value?: number;
  total_courses_sold: number;
  total_books_shipped: number;
  total_orders_count?: number;
  total_courses_count?: number;
  active_sessions_count?: number;
  active_streams_today: number;
  monthly_sales_growth: string;
  revenue_7days?: TimeSeriesPoint[];
  revenue_30days?: TimeSeriesPoint[];
}

export interface StudentCourseProgressItem {
  course_id: string;
  total_chapters: number;
  completed_chapters: number;
  progress_percent: number;
  last_chapter_id?: number | null;
  last_chapter_title?: string | null;
  last_pos_sec: number;
  updated_at?: string | null;
}

export interface StudentOverview {
  enrolled_courses_count: number;
  overall_progress_percent: number;
  notes_count: number;
  paid_orders_count: number;
  certificates_count: number;
  courses_progress: StudentCourseProgressItem[];
  activity_today: TimeSeriesPoint[];
  activity_7days: TimeSeriesPoint[];
  activity_30days: TimeSeriesPoint[];
}
