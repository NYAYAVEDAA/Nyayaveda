import { useAuth } from "../context/AuthContext";
import HeroSection from "../components/home/HeroSection";
import TrustSection from "../components/home/TrustSection";
import ServicesSection from "../components/home/ServicesSection";
import AIAgentsSection from "../components/home/AIAgentsSection";
import AICapabilitiesSection from "../components/home/AICapabilitiesSection";
import HowItWorksSection from "../components/home/HowItWorksSection";
import WorkspacePreviewSection from "../components/home/WorkspacePreviewSection";
import SecuritySection from "../components/home/SecuritySection";
import AboutSection from "../components/home/AboutSection";
import FAQSection from "../components/home/FAQSection";
import CTASection from "../components/home/CTASection";
import Footer from "../components/home/Footer";

export default function HomePage() {
  const { user, isLawyer, isAdmin } = useAuth();
  const workspacePath = user ? (isLawyer || isAdmin ? "/cases" : "/dashboard") : "/login";

  return (
    <div className="bg-[#F8F9FC] text-[#182033]">
      <HeroSection workspacePath={workspacePath} />
      <TrustSection />
      <ServicesSection workspacePath={workspacePath} />
      <AIAgentsSection />
      <AICapabilitiesSection />
      <HowItWorksSection />
      <WorkspacePreviewSection />
      <SecuritySection />
      <AboutSection />
      <FAQSection />
      <CTASection workspacePath={workspacePath} />
      <Footer workspacePath={workspacePath} />
    </div>
  );
}
