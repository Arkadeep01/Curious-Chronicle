import { useEffect } from "react";
import { Routes, Route, BrowserRouter } from "react-router-dom";

import Index from "./views/core/index";
import Detail from "./views/core/Details";
import Category from "./views/core/Category";
import AuthorProfile from "./views/core/AuthorProfile";
import About from "./views/pages/About";
import Contact from "./views/pages/Contact";
import Register from "./views/auth/Register";
import Login from "./views/auth/Login";
import ForgotPassword from "./views/auth/ForgotPassword";
import CreatePassword from "./views/auth/CreatePassword";
import Dashboard from "./views/dashboard/Dashboard";
import Posts from "./views/dashboard/Posts";
import AddPost from "./views/dashboard/AddPost";
import EditPost from "./views/dashboard/EditPost";
import Profile from "./views/dashboard/Profile";
import StoriesPage from "./views/dashboard/storiesPage";
import Press from "./views/pages/Press";
import NotFound from "./errors/NotFound";
import Preview from "./components/Preview";

import MainWrapper from "./layouts/MainWrapper";
import PrivateRoute from "./layouts/PrivateRoute";
import PublicRoute from "./layouts/PublicRoute";
import "./index.css";
import "./App.css";

function App() {
  useEffect(() => {
    const dot = document.querySelector(".cursor-nib");
    const ring = document.querySelector(".cursor-ring");

    if (!dot || !ring) return;

    const root = document.documentElement;
    const canUseCustomCursor = window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    if (!canUseCustomCursor) return;
    root.classList.add("custom-cursor-active");

    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const magneticSelector = [
      ".trending-hero-title",
      ".trending-small-title",
      ".story-grid-title",
      ".clickable-author",
      ".author-btn",
      ".category-item",
      ".author-box h4",
    ].join(", ");

    let mouseX = 0;
    let mouseY = 0;
    let ringX = 0;
    let ringY = 0;
    let rafId = 0;
    let activeMagnetic = null;

    const setDot = (x, y) => {
      dot.style.left = `${x}px`;
      dot.style.top = `${y}px`;
    };

    const setRing = (x, y) => {
      ring.style.left = `${x}px`;
      ring.style.top = `${y}px`;
    };

    const getMagneticTarget = (x, y) => {
      if (reduceMotion.matches) return null;
      const elements = document.querySelectorAll(magneticSelector);
      let best = null;

      elements.forEach((el) => {
        const rect = el.getBoundingClientRect();
        if (!rect.width || !rect.height) return;
        const radius = 28;
        const expanded = {
          left: rect.left - radius,
          right: rect.right + radius,
          top: rect.top - radius,
          bottom: rect.bottom + radius,
        };
        const inside =
          x >= expanded.left &&
          x <= expanded.right &&
          y >= expanded.top &&
          y <= expanded.bottom;
        if (!inside) return;

        const cx = rect.left + rect.width / 2;
        const cy = rect.top + rect.height / 2;
        const dx = x - cx;
        const dy = y - cy;
        const dist = Math.hypot(dx, dy);

        if (!best || dist < best.dist) {
          best = { el, rect, dist, cx, cy };
        }
      });

      return best;
    };

    const render = () => {
      rafId = 0;
      let targetX = mouseX;
      let targetY = mouseY;

      const magnetic = getMagneticTarget(mouseX, mouseY);
      activeMagnetic = magnetic?.el || null;

      if (magnetic) {
        const strength = 0.35;
        targetX = mouseX + (magnetic.cx - mouseX) * strength;
        targetY = mouseY + (magnetic.cy - mouseY) * strength;
        ring.classList.add("cursor-magnetic");
      } else {
        ring.classList.remove("cursor-magnetic");
      }

      // Smooth ring follow for a natural magnetic feel.
      ringX += (targetX - ringX) * 0.28;
      ringY += (targetY - ringY) * 0.28;

      setDot(mouseX, mouseY);
      setRing(ringX, ringY);
    };

    const queueRender = () => {
      if (!rafId) rafId = window.requestAnimationFrame(render);
    };

    const moveCursor = (e) => {
      mouseX = e.clientX;
      mouseY = e.clientY;
      queueRender();
    };

    const hover = (e) => {
      ring.classList.add("cursor-hover");
      if (e?.currentTarget?.matches?.(magneticSelector)) {
        ring.classList.add("cursor-magnetic");
      }
    };
    const unhover = () => {
      if (!activeMagnetic) ring.classList.remove("cursor-magnetic");
      ring.classList.remove("cursor-hover");
    };

    const attachListeners = () => {
      document.querySelectorAll("a, button, .logo, .clickable-author").forEach((el) => {
        if (el.dataset.cursorBound === "true") return;
        el.dataset.cursorBound = "true";
        el.addEventListener("mouseenter", hover);
        el.addEventListener("mouseleave", unhover);
      });
    };

    const mutationObserver = new MutationObserver(attachListeners);
    mutationObserver.observe(document.body, { childList: true, subtree: true });

    window.addEventListener("mousemove", moveCursor, { passive: true });
    attachListeners();

    return () => {
      window.removeEventListener("mousemove", moveCursor);
      mutationObserver.disconnect();
      if (rafId) window.cancelAnimationFrame(rafId);
      root.classList.remove("custom-cursor-active");
    };
  }, []);

  return (
    <>
      <div className="cursor-nib">
        <svg viewBox="0 0 24 24" className="nib-svg">
          <path d="M12 2L19 21L12 17L5 21L12 2Z" />
          <circle cx="12" cy="13" r="1.5" fill="#fff"/>
        </svg>
      </div>
      <div className="cursor-ring"></div>
      <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <MainWrapper>
          <Routes>
            <Route path="/" element={<Index />} />
            <Route path="/post/:blog/" element={<Detail />} />
            <Route path="/category/:blog/" element={<Category />} />
            <Route path="/category/" element={<Category />} />
            <Route path="/preview/" element={<Preview />} />
            <Route path="/about/" element={<About />} />
            <Route path="/contact/" element={<Contact />} />
            <Route path="/press" element={<Press />} />

            <Route path="/register" element={<PublicRoute><Register /></PublicRoute>} />
            <Route path="/register/" element={<PublicRoute><Register /></PublicRoute>} />
            <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
            <Route path="/login/" element={<PublicRoute><Login /></PublicRoute>} />
            <Route path="/forgot-password" element={<PublicRoute><ForgotPassword /></PublicRoute>} />
            <Route path="/forgot-password/" element={<PublicRoute><ForgotPassword /></PublicRoute>} />
            <Route path="/create-password" element={<PublicRoute><CreatePassword /></PublicRoute>} />
            
            <Route path="/dashboard/" element={<PrivateRoute><Dashboard /></PrivateRoute>} />
            <Route path="/author/:id/" element={<AuthorProfile />}/>
            <Route path="/posts/" element={<PrivateRoute><Posts /></PrivateRoute>} />
            <Route path="/addpost/" element={<PrivateRoute><AddPost /></PrivateRoute>} />
            <Route path="/edit-post/:id/" element={<PrivateRoute><EditPost /></PrivateRoute>} />
            <Route path="/profile/" element={<PrivateRoute><Profile /></PrivateRoute>} />
            <Route path="/stories" element={<PrivateRoute><StoriesPage /></PrivateRoute>} />
            <Route path="/not-found" element={<NotFound />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </MainWrapper>
      </BrowserRouter>
    </>
  );
}

export default App;
