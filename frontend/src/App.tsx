import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import RequireAuth from "./components/RequireAuth";
import Dashboard from "./pages/Dashboard";
import Lessons from "./pages/Lessons";
import LessonDetail from "./pages/LessonDetail";
import LessonNew from "./pages/LessonNew";
import Login from "./pages/Login";
import Vocabulary from "./pages/Vocabulary";
import Grammar from "./pages/Grammar";
import Practice from "./pages/Practice";
import Review from "./pages/Review";
import StudySession from "./pages/StudySession";
import Progress from "./pages/Progress";
import Settings from "./pages/Settings";
import Account from "./pages/Account";

export default function App() {
  return (
    <Routes>
      <Route path="/dang-nhap" element={<Login />} />
      <Route
        path="*"
        element={
          <RequireAuth>
            <Layout>
              <Routes>
                <Route path="/" element={<Dashboard />} />
                <Route path="/buoi-hoc" element={<StudySession />} />
                <Route path="/lessons" element={<Lessons />} />
                <Route path="/lessons/new" element={<LessonNew />} />
                <Route path="/lessons/:id" element={<LessonDetail />} />
                <Route path="/vocabulary" element={<Vocabulary />} />
                <Route path="/grammar" element={<Grammar />} />
                <Route path="/practice" element={<Practice />} />
                <Route path="/review" element={<Review />} />
                <Route path="/progress" element={<Progress />} />
                <Route path="/settings" element={<Settings />} />
                <Route path="/tai-khoan" element={<Account />} />
              </Routes>
            </Layout>
          </RequireAuth>
        }
      />
    </Routes>
  );
}
