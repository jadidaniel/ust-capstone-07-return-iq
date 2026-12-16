"use client";

import { useEffect } from "react";
import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  Brain,
  Lightbulb,
  Shield,
  Sparkles,
  TrendingUp,
  Upload,
  Zap,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/lib/auth";

const fadeIn = {
  initial: { opacity: 0, y: 20 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.6 },
};

const stagger = {
  animate: { transition: { staggerChildren: 0.1 } },
};

const features = [
  {
    icon: Brain,
    title: "AI-Powered Analysis",
    description:
      "Advanced NLP extracts complaint categories, severity levels, and sentiment from every review.",
  },
  {
    icon: BarChart3,
    title: "Visual Dashboards",
    description:
      "Beautiful charts showing complaint trends, sentiment distribution, and problematic SKUs.",
  },
  {
    icon: Lightbulb,
    title: "Smart Recommendations",
    description:
      "Actionable insights generated from patterns in your return data to reduce refund rates.",
  },
  {
    icon: Zap,
    title: "Instant Processing",
    description:
      "Upload your CSV and get comprehensive analysis in seconds, not hours of manual work.",
  },
  {
    icon: Shield,
    title: "Structured Outputs",
    description:
      "Deterministic AI with strict JSON schemas ensures consistent, reliable categorization.",
  },
  {
    icon: TrendingUp,
    title: "Refund Impact Estimation",
    description:
      "Understand the financial impact of issues and prioritize fixes by revenue potential.",
  },
];

const steps = [
  {
    icon: Upload,
    title: "Upload CSV",
    description: "Drop your product reviews or return data CSV file.",
  },
  {
    icon: Brain,
    title: "AI Analyzes",
    description: "Our AI extracts categories, issues, and sentiment.",
  },
  {
    icon: Sparkles,
    title: "Get Insights",
    description: "View actionable recommendations on your dashboard.",
  },
];

export default function LandingPage() {
  const router = useRouter();
  const { isAuthenticated, isLoading } = useAuth();

  // Redirect authenticated users straight to upload
  useEffect(() => {
    if (!isLoading && isAuthenticated) {
      router.replace("/dashboard");
    }
  }, [isAuthenticated, isLoading, router]);

  // Session restoration loading screen
  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white">
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="flex flex-col items-center gap-5"
        >
          <Image
            src="/logo/logo-main.svg"
            alt="ReturnIQ"
            width={34}
            height={34}
            className="opacity-70"
          />
          <div className="flex items-center gap-1.5">
            {[0, 1, 2].map((i) => (
              <motion.div
                key={i}
                className="h-1.5 w-1.5 rounded-full bg-brand-400"
                animate={{ opacity: [0.3, 1, 0.3] }}
                transition={{ duration: 1, repeat: Infinity, delay: i * 0.2 }}
              />
            ))}
          </div>
        </motion.div>
      </div>
    );
  }

  // Prevent landing page flash while redirect is pending
  if (isAuthenticated) return null;

  return (
    <div className="min-h-screen bg-white overflow-hidden">
      {/* Navbar */}
      <nav className="fixed top-0 z-50 w-full border-b border-gray-200 bg-white/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-6">
          <div className="flex items-center gap-2.5">
            <Image
              src="/logo/logo-main.svg"
              alt="ReturnIQ"
              width={28}
              height={28}
              className="flex-shrink-0"
            />
            <span className="text-lg font-bold tracking-tight text-gray-900">
              Return<span className="text-brand-500">IQ</span>
            </span>
          </div>

          <div className="hidden md:flex items-center gap-8">
            <a href="#features" className="text-sm text-gray-500 hover:text-gray-900 transition-colors">
              Features
            </a>
            <a href="#how-it-works" className="text-sm text-gray-500 hover:text-gray-900 transition-colors">
              How It Works
            </a>
          </div>

          <div className="flex items-center gap-3">
            <Button variant="ghost" size="sm" onClick={() => router.push("/login")}>
              Sign In
            </Button>
            <Button size="sm" onClick={() => router.push("/login")}>
              Get Started
            </Button>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative pt-32 pb-20 px-6">
        {/* Animated background gradient */}
        <div className="absolute inset-0 overflow-hidden">
          <div className="absolute -top-[40%] left-1/2 -translate-x-1/2 h-[600px] w-[900px] rounded-full bg-brand-100/50 blur-[120px] animate-pulse-slow" />
          <div className="absolute top-[20%] -left-[10%] h-[400px] w-[400px] rounded-full bg-purple-100/30 blur-[100px] animate-pulse-slow" />
          <div className="absolute top-[30%] -right-[10%] h-[300px] w-[300px] rounded-full bg-blue-100/30 blur-[100px] animate-pulse-slow" />
        </div>

        <motion.div
          initial="initial"
          animate="animate"
          variants={stagger}
          className="relative mx-auto max-w-5xl text-center"
        >
          {/* Badge */}
          <motion.div variants={fadeIn} className="mb-6 inline-flex items-center gap-2 rounded-full border border-gray-200 bg-gray-50 px-4 py-1.5 text-xs font-medium text-gray-600">
            <Sparkles className="h-3 w-3 text-brand-500" />
            AI-Powered Return Intelligence
          </motion.div>

          {/* Heading */}
          <motion.h1
            variants={fadeIn}
            className="text-5xl md:text-7xl font-bold tracking-tight leading-[1.1] mb-6"
          >
            Discover Why Customers{" "}
            <span className="gradient-text">Return Your Products</span>
          </motion.h1>

          {/* Subheading */}
          <motion.p
            variants={fadeIn}
            className="mx-auto max-w-2xl text-lg md:text-xl text-gray-500 mb-10 leading-relaxed"
          >
            AI-powered review intelligence for Shopify and D2C brands. Upload
            reviews, get instant analysis of complaints, sentiment, and
            actionable recommendations.
          </motion.p>

          {/* CTAs */}
          <motion.div variants={fadeIn} className="flex flex-col sm:flex-row items-center justify-center gap-4">
            <Button size="lg" className="text-base px-8 h-13" onClick={() => router.push("/login")}>
              Start Analyzing
              <ArrowRight className="h-4 w-4" />
            </Button>
            <Button variant="outline" size="lg" className="text-base px-8 h-13" onClick={() => router.push("/login")}>
              Sign In to Dashboard
            </Button>
          </motion.div>

          {/* Dashboard Preview */}
          <motion.div
            variants={fadeIn}
            className="mt-20 relative"
          >
            <div className="absolute inset-0 bg-gradient-to-t from-white via-transparent to-transparent z-10 pointer-events-none" />
            <div className="glass-card p-2 glow-accent">
              <div className="rounded-xl bg-gray-50 border border-gray-200 p-6 space-y-4">
                {/* Mock dashboard header */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="h-3 w-3 rounded-full bg-red-500/80" />
                    <div className="h-3 w-3 rounded-full bg-yellow-500/80" />
                    <div className="h-3 w-3 rounded-full bg-green-500/80" />
                  </div>
                  <div className="text-xs text-gray-400 font-mono">returniq.app/dashboard</div>
                </div>
                {/* Mock stat cards */}
                <div className="grid grid-cols-4 gap-3">
                  {[
                    { label: "Total Reviews", value: "247" },
                    { label: "Negative %", value: "62.3%" },
                    { label: "Top Issue", value: "Sizing" },
                    { label: "Refund Impact", value: "$6,930" },
                  ].map((stat) => (
                    <div key={stat.label} className="rounded-lg bg-white border border-gray-200 p-3">
                      <div className="text-[10px] text-gray-400 mb-1">{stat.label}</div>
                      <div className="text-sm font-semibold text-gray-900">{stat.value}</div>
                    </div>
                  ))}
                </div>
                {/* Mock chart */}
                <div className="flex items-end gap-1.5 h-32 px-4 pt-4">
                  {[65, 45, 30, 20, 15, 10].map((h, i) => (
                    <motion.div
                      key={i}
                      initial={{ height: 0 }}
                      animate={{ height: `${h}%` }}
                      transition={{ delay: 0.8 + i * 0.1, duration: 0.6 }}
                      className="flex-1 rounded-t bg-gradient-to-t from-brand-600 to-brand-400 opacity-80"
                    />
                  ))}
                </div>
              </div>
            </div>
          </motion.div>
        </motion.div>
      </section>

      {/* Features Section */}
      <section id="features" className="py-24 px-6">
        <div className="mx-auto max-w-6xl">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-16"
          >
            <h2 className="text-3xl md:text-4xl font-bold mb-4">
              Everything you need to understand returns
            </h2>
            <p className="text-lg text-gray-500 max-w-2xl mx-auto">
              From raw review data to actionable intelligence in seconds.
            </p>
          </motion.div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
            {features.map((feature, i) => (
              <motion.div
                key={feature.title}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.1 }}
                className="group glass-card p-6 hover-glow transition-all duration-300 hover:border-brand-500/20"
              >
                <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 border border-brand-200 group-hover:bg-brand-100 transition-colors">
                  <feature.icon className="h-5 w-5 text-brand-600" />
                </div>
                <h3 className="text-base font-semibold text-gray-900 mb-2">
                  {feature.title}
                </h3>
                <p className="text-sm text-gray-500 leading-relaxed">
                  {feature.description}
                </p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="py-24 px-6 border-t border-gray-200">
        <div className="mx-auto max-w-4xl">
          <motion.div
            initial={{ opacity: 0, y: 20 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }}
            className="text-center mb-16"
          >
            <h2 className="text-3xl md:text-4xl font-bold mb-4">
              Three steps to clarity
            </h2>
            <p className="text-lg text-gray-500">
              From messy CSVs to structured intelligence.
            </p>
          </motion.div>

          <div className="grid md:grid-cols-3 gap-8">
            {steps.map((step, i) => (
              <motion.div
                key={step.title}
                initial={{ opacity: 0, y: 20 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ delay: i * 0.15 }}
                className="text-center"
              >
                <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 border border-brand-200">
                  <step.icon className="h-6 w-6 text-brand-600" />
                </div>
                <div className="mb-2 text-xs font-medium text-brand-600">
                  Step {i + 1}
                </div>
                <h3 className="text-lg font-semibold text-gray-900 mb-2">
                  {step.title}
                </h3>
                <p className="text-sm text-gray-500">{step.description}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-gray-200 py-12 px-6">
        <div className="mx-auto max-w-6xl flex flex-col md:flex-row items-center justify-between gap-6">
          <div className="flex items-center gap-2.5">
            <Image
              src="/logo/logo-main.svg"
              alt="ReturnIQ"
              width={22}
              height={22}
              className="flex-shrink-0 opacity-70"
            />
            <span className="text-sm font-semibold text-gray-900">
              Return<span className="text-brand-500">IQ</span>
            </span>
          </div>
          <p className="text-xs text-gray-400">
            &copy; 2026 ReturnIQ. All rights reserved.
          </p>
          <div className="flex gap-6">
            <a href="#" className="text-xs text-gray-400 hover:text-gray-600 transition-colors">
              Privacy
            </a>
            <a href="#" className="text-xs text-gray-400 hover:text-gray-600 transition-colors">
              Terms
            </a>
            <a href="#" className="text-xs text-gray-400 hover:text-gray-600 transition-colors">
              Contact
            </a>
          </div>
        </div>
      </footer>

    </div>
  );
}
