import { Link } from "react-router-dom";
import { Scale } from "lucide-react";

export default function Footer({ workspacePath = "/login" }) {
  return (
    <footer className="border-t border-white/10 bg-[#0B1328] text-slate-300">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-12">
          <div className="md:col-span-5">
            <Link to="/" className="inline-flex items-center gap-2.5 text-lg font-bold text-white">
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-[#101B35] ring-1 ring-[#C6A15B]/60">
                <Scale className="h-4 w-4 text-[#C6A15B]" />
              </span>
              <span className="font-legal-serif tracking-wide">NYAYAVEDA</span>
            </Link>
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-slate-400">
              AI-powered legal assistance, verified advocate discovery, and permission-aware case
              preparation workflows designed for Indian legal practice.
            </p>
          </div>

          <div className="md:col-span-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#E7CD95]">
              Platform
            </h3>
            <ul className="mt-3 space-y-2 text-sm">
              <li>
                <a href="#home" className="hover:text-white">
                  Home
                </a>
              </li>
              <li>
                <a href="#ai-agents" className="hover:text-white">
                  AI Agents
                </a>
              </li>
              <li>
                <a href="#capabilities" className="hover:text-white">
                  AI Capabilities
                </a>
              </li>
              <li>
                <a href="#how-it-works" className="hover:text-white">
                  How It Works
                </a>
              </li>
              <li>
                <a href="#about" className="hover:text-white">
                  About Us
                </a>
              </li>
            </ul>
          </div>

          <div className="md:col-span-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#E7CD95]">
              Individual Services
            </h3>
            <ul className="mt-3 space-y-2 text-sm">
              <li>
                <Link to="/discover" className="hover:text-white">
                  Legal Discovery
                </Link>
              </li>
              <li>
                <Link to="/lawyers/verified" className="hover:text-white">
                  Verified Lawyers
                </Link>
              </li>
              <li>
                <Link to="/register" className="hover:text-white">
                  Create Account
                </Link>
              </li>
              <li>
                <Link to="/login" className="hover:text-white">
                  Client Sign In
                </Link>
              </li>
            </ul>
          </div>

          <div className="md:col-span-3">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#E7CD95]">
              Lawyer &amp; Governance
            </h3>
            <ul className="mt-3 space-y-2 text-sm">
              <li>
                <Link to={workspacePath} className="hover:text-white">
                  Lawyer Workspace
                </Link>
              </li>
              <li>
                <a href="/api/v1/compliance/privacy-notice" target="_blank" rel="noreferrer" className="hover:text-white">
                  Privacy Policy (DPDP Notice)
                </a>
              </li>
              <li>
                <a href="#security" className="hover:text-white">
                  Terms &amp; Security Controls
                </a>
              </li>
              <li>
                <a href="#faq" className="hover:text-white">
                  Support &amp; FAQ
                </a>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 border-t border-white/10 pt-6 text-xs leading-relaxed text-slate-400">
          <p>
            NYAYAVEDA provides technology-assisted legal information and professional workflow
            tools. AI-generated content may require verification and does not replace advice from
            a qualified legal professional.
          </p>
        </div>
      </div>
    </footer>
  );
}
