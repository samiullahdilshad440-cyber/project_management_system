import { useAuth } from '../context/AuthContext';
import StudentDashboard from './StudentDashboard';
import TeacherDashboard from './TeacherDashboard';

export default function Dashboard() {
  const { user } = useAuth();
  return user.role === 'teacher' ? <TeacherDashboard /> : <StudentDashboard />;
}
