/** Bố cục chính: thanh điều hướng trái (máy tính) + thanh dưới (điện thoại). */
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { type ReactNode, useEffect, useState } from "react";
import { useAuth } from "../lib/auth";

const NAV = [
  { to: "/", label: "Tổng quan", icon: "M3 12l9-8 9 8M5 10v10h5v-6h4v6h5V10" },
  { to: "/buoi-hoc", label: "Buổi học hôm nay", icon: "M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" },
  { to: "/lessons", label: "Bài học của tôi", icon: "M4 19.5A2.5 2.5 0 016.5 17H20M4 19.5A2.5 2.5 0 016.5 22H20V2H6.5A2.5 2.5 0 004 4.5v15z" },
  { to: "/vocabulary", label: "Từ vựng", icon: "M4 6h16M4 12h16M4 18h10" },
  { to: "/grammar", label: "Ngữ pháp", icon: "M8 9l-4 3 4 3m8-6l4 3-4 3m-3-9l-2 12" },
  { to: "/practice", label: "Phòng luyện tập", icon: "M13 10V3L4 14h7v7l9-11h-7z" },
  { to: "/review", label: "Ôn tập", icon: "M4 4v5h5M20 20v-5h-5M4 9a8 8 0 0114-3m2 9a8 8 0 01-14 3" },
  { to: "/progress", label: "Tiến độ học tập", icon: "M18 20V10M12 20V4M6 20v-6" },
  { to: "/settings", label: "Cài đặt", icon: "M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" },
];

function NavIcon({ path }: { path: string }) {
  return (
    <svg className="h-5 w-5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
      <path strokeLinecap="round" strokeLinejoin="round" d={path} />
    </svg>
  );
}

export default function Layout({ children }: { children: ReactNode }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [now, setNow] = useState(() => new Date());

  // Đồng hồ nhỏ trên header (cập nhật mỗi phút)
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 60_000);
    return () => clearInterval(t);
  }, []);

  const doLogout = async () => {
    await logout();
    navigate("/dang-nhap", { replace: true });
  };

  const currentLabel = NAV.find((n) => n.to === location.pathname)?.label ?? "HANGUL FLOW";

  return (
    <div className="min-h-dvh lg:flex">
      {/* Thanh điều hướng trái — máy tính */}
      <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-neutral-200 bg-white lg:flex">
        <div className="flex items-center gap-2.5 px-5 py-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary-600 text-lg font-bold text-white lang-ko">한</div>
          <div>
            <div className="text-sm font-bold tracking-wide text-neutral-900">HANGUL FLOW</div>
            <div className="text-[11px] text-neutral-400">Gia sư tiếng Hàn</div>
          </div>
        </div>
        <nav className="flex-1 space-y-0.5 px-3" aria-label="Điều hướng chính">
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                  isActive ? "bg-primary-50 text-primary-700" : "text-neutral-600 hover:bg-neutral-50 hover:text-neutral-900"
                }`
              }
            >
              <NavIcon path={item.icon} />
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="border-t border-neutral-100 px-3 py-3">
          <NavLink
            to="/tai-khoan"
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                isActive ? "bg-primary-50 text-primary-700" : "text-neutral-600 hover:bg-neutral-50 hover:text-neutral-900"
              }`
            }
          >
            <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-primary-100 text-xs font-bold text-primary-700">
              {(user?.display_name || user?.username || "?").charAt(0).toUpperCase()}
            </div>
            <span className="truncate">{user?.display_name || user?.username}</span>
          </NavLink>
          <button
            onClick={() => void doLogout()}
            className="mt-0.5 flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-neutral-500 hover:bg-neutral-50 hover:text-neutral-900"
          >
            <svg className="h-5 w-5 shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
              <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9" />
            </svg>
            Đăng xuất
          </button>
        </div>
      </aside>

      {/* Nội dung chính */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Header — điện thoại */}
        <header className="sticky top-0 z-40 flex items-center justify-between border-b border-neutral-200 bg-white/95 px-4 py-3 backdrop-blur lg:hidden">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-600 text-base font-bold text-white lang-ko">한</div>
            <span className="text-sm font-bold text-neutral-900">{currentLabel}</span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-xs text-neutral-400">
              {now.getDate()}/{now.getMonth() + 1}
            </span>
            <button onClick={() => void doLogout()} className="rounded-lg p-1.5 text-neutral-400 hover:bg-neutral-100 hover:text-neutral-600" aria-label="Đăng xuất">
              <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.8" aria-hidden="true">
                <path strokeLinecap="round" strokeLinejoin="round" d="M15.75 9V5.25A2.25 2.25 0 0013.5 3h-6a2.25 2.25 0 00-2.25 2.25v13.5A2.25 2.25 0 007.5 21h6a2.25 2.25 0 002.25-2.25V15m3 0l3-3m0 0l-3-3m3 3H9" />
              </svg>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-5xl flex-1 px-4 pb-24 pt-5 lg:px-8 lg:pb-10 lg:pt-7">{children}</main>

        {/* Thanh điều hướng dưới — điện thoại */}
        <nav
          className="fixed bottom-0 left-0 right-0 z-40 flex border-t border-neutral-200 bg-white pb-[env(safe-area-inset-bottom)] lg:hidden"
          aria-label="Điều hướng chính"
        >
          {NAV.slice(0, 5).map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className={({ isActive }) =>
                `flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] font-medium ${
                  isActive ? "text-primary-700" : "text-neutral-400"
                }`
              }
            >
              <NavIcon path={item.icon} />
              <span className="max-w-full truncate px-1">{item.label.split(" ")[0]}</span>
            </NavLink>
          ))}
          <NavLink
            to="/settings"
            className={({ isActive }) =>
              `flex flex-1 flex-col items-center gap-0.5 py-2 text-[11px] font-medium ${isActive ? "text-primary-700" : "text-neutral-400"}`
            }
          >
            <NavIcon path={NAV[7].icon} />
            <span>Cài đặt</span>
          </NavLink>
        </nav>
      </div>
    </div>
  );
}
