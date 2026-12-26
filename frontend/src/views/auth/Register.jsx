import { useState } from "react";
import Header from "../partials/header";
import { Link, useNavigate } from "react-router-dom";
import { register } from "../../utils/auth";
import Toast from "../../plugin/toast";
import { Apple } from "lucide-react";
import { FcGoogle } from "react-icons/fc";

function Register() {
  const [agree, setAgree] = useState(false);
  const [bioData, setBioData] = useState({
    full_name: "",
    email: "",
    password: "",
    password2: "",
  });
  const [fieldErrors, setFieldErrors] = useState({});
  const [isLoading, setIsLoading] = useState(false);
  const navigate = useNavigate();

  const handleChange = (e) => {
    const { name, value } = e.target;
    setBioData((prev) => ({
      ...prev,
      [name]: value,
    }));
    setFieldErrors((prev) => ({ ...prev, [name]: "", non_field_errors: "" }));
  };

  const normalizeErrors = (errorData) => {
    const out = {};
    if (!errorData || typeof errorData !== "object") return out;
    for (const [key, value] of Object.entries(errorData)) {
      if (Array.isArray(value)) out[key] = value[0];
      else if (typeof value === "string") out[key] = value;
    }
    if (!Object.keys(out).length && errorData.message) {
      out.non_field_errors = errorData.message;
    }
    return out;
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setFieldErrors({});

    const fullName = bioData.full_name.trim();
    const email = bioData.email.trim();
    const localErrors = {};

    if (!fullName) localErrors.full_name = "Full name is required.";
    if (!email) localErrors.email = "Email is required.";
    if (!bioData.password) localErrors.password = "Password is required.";
    if (!bioData.password2) localErrors.password2 = "Please confirm your password.";
    if (bioData.password && bioData.password2 && bioData.password !== bioData.password2) {
      localErrors.password2 = "Passwords do not match.";
    }
    if (!agree) localErrors.terms = "You must agree to the Terms & Conditions.";

    if (Object.keys(localErrors).length) {
      setFieldErrors(localErrors);
      Toast("warning", Object.values(localErrors)[0]);
      return;
    }

    try {
      setIsLoading(true);

      const { data, error } = await register(
        fullName,
        email,
        bioData.password,
        bioData.password2,
      );

      if (error) {
        const normalized = normalizeErrors(error);
        setFieldErrors(normalized);
        const message =
          normalized.password ||
          normalized.password2 ||
          normalized.email ||
          normalized.full_name ||
          normalized.non_field_errors ||
          "Registration failed. Please check your details.";
        Toast("error", message);
        // Keep entered values so the user can fix them; clear passwords on auth rejection.
        if (normalized.password || normalized.password2) {
          setBioData((prev) => ({ ...prev, password: "", password2: "" }));
        }
        return;
      }

      Toast("success", "Account created successfully");
      // register() signs the user in when possible; navigate to home/dashboard.
      if (data) {
        navigate("/", { replace: true });
      } else {
        navigate("/login/", { replace: true });
      }
    } catch (err) {
      console.error(err);
      Toast("error", "Something went wrong. Please try again.");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <>
      <Header />

      <div className="register-wrapper">
        <div className="register-card">
          {/* LEFT SIDE (IMAGE PANEL) */}
          <div className="register-left">
            <img src="/images/signup.png" alt="Signup Illustration" />
            <div className="overlay">
              <h2>
                Capturing Moments,
                <br />
                Creating Memories
              </h2>
            </div>
          </div>

          {/* RIGHT SIDE (FORM) */}
          <div className="register-right">
            <h2 style={{color: "goldenrod"}}>Create an account</h2>
            <p className="login-link" style={{color: "whitesmoke"}}>
              Already have an account? <Link to="/login/">Log in</Link>
            </p>

            <form onSubmit={handleRegister} noValidate>
              {fieldErrors.non_field_errors ? (
                <p className="auth-field-error" role="alert">{fieldErrors.non_field_errors}</p>
              ) : null}

              {/* NAME ROW */}
              <div className="row-input">
                <input
                  type="text"
                  name="full_name"
                  value={bioData.full_name}
                  onChange={handleChange}
                  placeholder="Full name"
                  required
                />
              </div>
              {fieldErrors.full_name ? <p className="auth-field-error">{fieldErrors.full_name}</p> : null}

              {/* EMAIL */}
              <input
                type="email"
                name="email"
                value={bioData.email}
                onChange={handleChange}
                placeholder="Email"
                required
              />
              {fieldErrors.email ? <p className="auth-field-error">{fieldErrors.email}</p> : null}

              {/* PASSWORD */}
              <input
                type="password"
                name="password"
                value={bioData.password}
                onChange={handleChange}
                placeholder="Enter your password"
                required
              />
              {fieldErrors.password ? <p className="auth-field-error">{fieldErrors.password}</p> : null}

              {/* CONFIRM */}
              <input
                type="password"
                name="password2"
                value={bioData.password2}
                onChange={handleChange}
                placeholder="Confirm password"
                required
              />
              {fieldErrors.password2 ? <p className="auth-field-error">{fieldErrors.password2}</p> : null}

              {/* TERMS */}
              <label className="terms">
                <input
                  type="checkbox"
                  checked={agree}
                  onChange={(e) => {
                    setAgree(e.target.checked);
                    setFieldErrors((prev) => ({ ...prev, terms: "" }));
                  }}
                />
                <span>I agree to the Terms & Conditions</span>
              </label>
              {fieldErrors.terms ? <p className="auth-field-error">{fieldErrors.terms}</p> : null}

              {/* BUTTON */}
              <button disabled={isLoading} className="register-btn">
                {isLoading ? "Processing..." : "Create account"}
              </button>
            </form>

            {/* SOCIAL */}
            <div className="divider">Or register with</div>

            <div className="social-buttons">
              <button className="google">
                <FcGoogle size={18} /> Google
              </button>
              <button className="apple">
                <Apple size={18} /> Apple
              </button>
            </div>
          </div>
        </div>
      </div>
    </>
  );
}

export default Register;
