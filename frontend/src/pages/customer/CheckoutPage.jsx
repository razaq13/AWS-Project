import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Banknote,
  CheckCircle2,
  Clock,
  CreditCard,
  Loader2,
  MapPin,
  Phone,
  ShieldCheck,
  ShoppingBag,
  Smartphone,
  Store,
  User,
} from "lucide-react";
import DashboardLayout from "../../layouts/DashboardLayout";
import EmptyState from "../../components/EmptyState";
import LoadingSpinner from "../../components/LoadingSpinner";
import { PAYMENT_METHODS, ROLES } from "../../utils/constants";
import { useAuth } from "../../hooks/useAuth";
import { useCart } from "../../hooks/useCart";
import { useToast } from "../../hooks/useToast";
import orderService from "../../services/orderService";
import paymentService from "../../services/paymentService";
import { formatCurrency } from "../../utils/formatters";

const UPI_VPA_RE = /^[a-zA-Z0-9._-]{2,256}@[a-zA-Z]{2,64}$/;

function createIdempotencyKey() {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `idem_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }
    const existing = document.querySelector('script[src="https://checkout.razorpay.com/v1/checkout.js"]');
    if (existing) {
      existing.addEventListener("load", () => resolve(true), { once: true });
      existing.addEventListener("error", () => resolve(false), { once: true });
      return;
    }
    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.async = true;
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);
    document.body.appendChild(script);
  });
}

function getMethodIcon(methodId) {
  if (methodId === "UPI") return Smartphone;
  if (methodId === "CARD") return CreditCard;
  return Banknote;
}

export default function CheckoutPage() {
  const { user } = useAuth();
  const { cart, loading: cartLoading, refreshCart } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [preview, setPreview] = useState(null);
  const [loadingPreview, setLoadingPreview] = useState(true);
  const [previewError, setPreviewError] = useState("");
  const [paymentConfig, setPaymentConfig] = useState(null);

  const [deliveryAddress, setDeliveryAddress] = useState(user?.address || "");
  const [paymentMethod, setPaymentMethod] = useState("UPI");
  const [upiId, setUpiId] = useState("");
  const [upiError, setUpiError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Active UPI collect approval polling state
  const [upiSession, setUpiSession] = useState(null);
  const [secondsLeft, setSecondsLeft] = useState(300);
  const pollTimerRef = useRef(null);
  const countdownTimerRef = useRef(null);

  const idempotencyKeyRef = useRef(createIdempotencyKey());
  const addressInitializedRef = useRef(false);

  const clearTimers = useCallback(() => {
    if (pollTimerRef.current) {
      clearInterval(pollTimerRef.current);
      pollTimerRef.current = null;
    }
    if (countdownTimerRef.current) {
      clearInterval(countdownTimerRef.current);
      countdownTimerRef.current = null;
    }
  }, []);

  useEffect(() => () => clearTimers(), [clearTimers]);

  useEffect(() => {
    let mounted = true;
    paymentService
      .getConfig()
      .then((res) => {
        if (mounted) {
          setPaymentConfig(res.data?.payment_config || null);
        }
      })
      .catch(() => {
        if (mounted) setPaymentConfig({ online_payments_enabled: false, mode: "unconfigured" });
      });
    return () => {
      mounted = false;
    };
  }, []);

  const loadPreview = useCallback(async () => {
    if (!cartLoading && cart.items.length === 0) {
      setPreview(null);
      setLoadingPreview(false);
      return;
    }

    setLoadingPreview(true);
    setPreviewError("");
    try {
      const res = await orderService.previewCheckout({
        delivery_address: deliveryAddress.trim() || undefined,
      });
      const checkout = res.data?.checkout;
      setPreview(checkout);
      if (!addressInitializedRef.current && checkout?.delivery_address) {
        setDeliveryAddress(checkout.delivery_address);
        addressInitializedRef.current = true;
      }
    } catch (err) {
      setPreviewError(err?.message || "Unable to load checkout summary");
    } finally {
      setLoadingPreview(false);
    }
  }, [cartLoading, cart.items.length]);

  useEffect(() => {
    if (!cartLoading) {
      loadPreview();
    }
  }, [cartLoading, cart.items.length, loadPreview]);

  useEffect(() => {
    idempotencyKeyRef.current = createIdempotencyKey();
  }, [cart.restaurant_id, cart.item_count, cart.subtotal]);

  const startUpiPolling = useCallback(
    (order, paymentInfo) => {
      clearTimers();
      const totalSeconds = paymentInfo?.expires_in_seconds || 300;
      setSecondsLeft(totalSeconds);
      setUpiSession({ order, payment: paymentInfo, status: "AWAITING_UPI_APPROVAL", error: "" });

      countdownTimerRef.current = setInterval(() => {
        setSecondsLeft((prev) => {
          if (prev <= 1) {
            clearTimers();
            setUpiSession((curr) =>
              curr
                ? {
                    ...curr,
                    status: "EXPIRED",
                    error: "UPI collect request expired before approval. You can retry payment from My Orders.",
                  }
                : null
            );
            return 0;
          }
          return prev - 1;
        });
      }, 1000);

      pollTimerRef.current = setInterval(async () => {
        try {
          const statusRes = await paymentService.getPaymentStatus(order.order_id);
          const p = statusRes.data?.payment;
          if (!p) return;
          if (p.payment_status === "PAID") {
            clearTimers();
            showToast("Payment verified and completed!", "success");
            await refreshCart();
            navigate(`/customer/orders/${order.order_id}/confirmation`, {
              state: { order: { ...order, ...p } },
              replace: true,
            });
          } else if (p.payment_status === "FAILED") {
            clearTimers();
            setUpiSession((curr) =>
              curr
                ? {
                    ...curr,
                    status: "FAILED",
                    error: p.payment_failure_reason || "Payment declined by your UPI app or bank.",
                  }
                : null
            );
          }
        } catch {
          // keep polling briefly until timeout
        }
      }, 3000);
    },
    [clearTimers, navigate, refreshCart, showToast]
  );

  const handlePlaceOrder = async (e) => {
    e.preventDefault();
    if (submitting) return;
    setUpiError("");

    const trimmedAddress = deliveryAddress.trim();
    if (trimmedAddress.length < 5) {
      showToast("Please enter a valid delivery address (at least 5 characters).", "error");
      return;
    }

    const cleanUpi = upiId.trim().toLowerCase();
    if (paymentMethod === "UPI") {
      if (!UPI_VPA_RE.test(cleanUpi)) {
        setUpiError("Enter a valid UPI ID (e.g. yourname@okaxis, 9876543210@ybl, name@paytm).");
        return;
      }
      if (paymentConfig && !paymentConfig.online_payments_enabled) {
        showToast(
          "Live UPI gateway is not configured yet. Add RAZORPAY_KEY_ID & RAZORPAY_KEY_SECRET in backend/.env or choose Cash on Delivery.",
          "error"
        );
        return;
      }
    }

    if (paymentMethod === "CARD" && paymentConfig && !paymentConfig.online_payments_enabled) {
      showToast(
        "Live Card gateway is not configured yet. Add RAZORPAY_KEY_ID & RAZORPAY_KEY_SECRET in backend/.env or choose Cash on Delivery.",
        "error"
      );
      return;
    }

    setSubmitting(true);
    try {
      const orderPayload = {
        delivery_address: trimmedAddress,
        payment_method: paymentMethod,
      };
      if (paymentMethod === "UPI") {
        orderPayload.upi_id = cleanUpi;
      }

      const res = await orderService.placeOrder(orderPayload, idempotencyKeyRef.current);
      const placedOrder = res.data?.order;
      idempotencyKeyRef.current = createIdempotencyKey();
      await refreshCart();

      if (paymentMethod === "COD") {
        showToast(`Order ${placedOrder.order_id} placed with Cash on Delivery!`, "success");
        navigate(`/customer/orders/${placedOrder.order_id}/confirmation`, {
          state: { order: placedOrder },
          replace: true,
        });
        return;
      }

      if (paymentMethod === "UPI") {
        try {
          const upiRes = await paymentService.initiateUpiCollect(placedOrder.order_id, cleanUpi);
          showToast(upiRes.data?.payment?.message || "UPI request sent to your app!", "info");
          startUpiPolling(upiRes.data?.order || placedOrder, upiRes.data?.payment);
        } catch (payErr) {
          showToast(
            payErr?.message ||
              "Order created, but UPI collect request could not be sent. Check payment gateway config.",
            "error"
          );
          navigate(`/customer/orders/${placedOrder.order_id}/confirmation`, {
            state: { order: placedOrder },
            replace: true,
          });
        }
        return;
      }

      if (paymentMethod === "CARD") {
        try {
          const scriptOk = await loadRazorpayScript();
          if (!scriptOk) {
            showToast("Unable to load Razorpay Checkout script.", "error");
            navigate(`/customer/orders/${placedOrder.order_id}/confirmation`, {
              state: { order: placedOrder },
              replace: true,
            });
            return;
          }
          const cardRes = await paymentService.initiateCardPayment(placedOrder.order_id);
          const ck = cardRes.data?.checkout;
          const rzp = new window.Razorpay({
            key: ck.key_id,
            amount: ck.amount_paise,
            currency: ck.currency,
            name: ck.merchant_name,
            description: ck.description,
            order_id: ck.gateway_order_id,
            prefill: ck.prefill,
            theme: { color: "#f97316" },
            handler: async (response) => {
              try {
                const verifyRes = await paymentService.verifyPayment({
                  order_id: placedOrder.order_id,
                  razorpay_order_id: response.razorpay_order_id,
                  razorpay_payment_id: response.razorpay_payment_id,
                  razorpay_signature: response.razorpay_signature,
                });
                showToast("Payment Done & Verified!", "success");
                navigate(`/customer/orders/${placedOrder.order_id}/confirmation`, {
                  state: { order: verifyRes.data?.order || placedOrder },
                  replace: true,
                });
              } catch (verErr) {
                showToast(verErr?.message || "Payment signature verification failed.", "error");
                navigate(`/customer/orders/${placedOrder.order_id}/confirmation`, {
                  state: { order: placedOrder },
                  replace: true,
                });
              }
            },
            modal: {
              ondismiss: () => {
                showToast("Payment cancelled before completion.", "info");
                navigate(`/customer/orders/${placedOrder.order_id}/confirmation`, {
                  state: { order: placedOrder },
                  replace: true,
                });
              },
            },
          });
          rzp.open();
        } catch (cardErr) {
          showToast(
            cardErr?.message ||
              "Order created, but card payment could not be initiated. Check payment gateway config.",
            "error"
          );
          navigate(`/customer/orders/${placedOrder.order_id}/confirmation`, {
            state: { order: placedOrder },
            replace: true,
          });
        }
      }
    } catch (err) {
      showToast(err?.message || "Failed to place order. Please try again.", "error");
      await loadPreview();
    } finally {
      setSubmitting(false);
    }
  };

  const formatTimer = (secs) => {
    const m = Math.floor(secs / 60);
    const s = secs % 60;
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  };

  return (
    <DashboardLayout role={ROLES.CUSTOMER}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <Link
              to="/customer/cart"
              className="inline-flex items-center gap-1.5 text-xs font-bold text-brand-600 hover:underline mb-2"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Shopping Cart
            </Link>
            <h1 className="text-2xl font-extrabold text-navy-900">Checkout</h1>
            <p className="text-sm text-slate-500">
              Review server-verified pricing, delivery details, and complete payment securely.
            </p>
          </div>
        </div>

        {cartLoading || loadingPreview ? (
          <LoadingSpinner label="Verifying items and calculating authoritative totals..." />
        ) : previewError ? (
          <div className="bg-white border border-red-200 rounded-2xl p-6 text-center space-y-3">
            <AlertCircle className="h-8 w-8 text-red-500 mx-auto" />
            <p className="text-sm font-semibold text-red-800">{previewError}</p>
            <div className="flex justify-center gap-3">
              <button
                type="button"
                onClick={loadPreview}
                className="px-4 py-2 rounded-xl bg-brand-500 text-white text-xs font-bold"
              >
                Retry Checkout Preview
              </button>
              <Link
                to="/customer/cart"
                className="px-4 py-2 rounded-xl border border-slate-200 text-navy-800 text-xs font-bold"
              >
                Return to Cart
              </Link>
            </div>
          </div>
        ) : !preview || !preview.items?.length ? (
          <EmptyState
            icon={ShoppingBag}
            title="Nothing to checkout"
            description="Your cart is empty. Add items from a restaurant before checking out."
            action={
              <Link
                to="/customer/restaurants"
                className="px-5 py-2.5 rounded-xl bg-brand-500 hover:bg-brand-600 text-white text-sm font-bold transition"
              >
                Browse Restaurants
              </Link>
            }
          />
        ) : (
          <form onSubmit={handlePlaceOrder} className="grid lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-7 space-y-5">
              {/* Contact & Delivery Details */}
              <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-4">
                <h2 className="text-base font-extrabold text-navy-900">
                  Delivery &amp; Contact Details
                </h2>

                <div className="grid sm:grid-cols-2 gap-3 text-xs">
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 flex items-center gap-2.5">
                    <User className="h-4 w-4 text-brand-500 shrink-0" />
                    <div>
                      <p className="text-slate-400 font-semibold">Customer</p>
                      <p className="text-navy-900 font-bold">
                        {preview.customer_name || user?.name}
                      </p>
                    </div>
                  </div>
                  <div className="p-3 rounded-xl bg-slate-50 border border-slate-100 flex items-center gap-2.5">
                    <Phone className="h-4 w-4 text-brand-500 shrink-0" />
                    <div>
                      <p className="text-slate-400 font-semibold">Contact Phone</p>
                      <p className="text-navy-900 font-bold">
                        {preview.contact_phone || user?.phone || "Not set"}
                      </p>
                    </div>
                  </div>
                </div>

                <div>
                  <label
                    htmlFor="checkout-delivery-address"
                    className="block text-xs font-bold uppercase tracking-wider text-slate-500 mb-2"
                  >
                    Delivery Address *
                  </label>
                  <div className="relative">
                    <MapPin className="h-4 w-4 text-slate-400 absolute left-3.5 top-3.5" />
                    <textarea
                      id="checkout-delivery-address"
                      rows={2}
                      required
                      value={deliveryAddress}
                      onChange={(e) => setDeliveryAddress(e.target.value)}
                      placeholder="Enter house/flat number, street, landmark, and city"
                      className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                    />
                  </div>
                </div>
              </div>

              {/* Payment Method */}
              <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="text-base font-extrabold text-navy-900">
                      Payment Method
                    </h2>
                    <p className="text-xs text-slate-500 mt-0.5">
                      Online payments are processed via Razorpay nodal/escrow account and verified server-side.
                    </p>
                  </div>
                  {paymentConfig?.online_payments_enabled ? (
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-[11px] font-bold text-emerald-700">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      {paymentConfig.mode === "live" ? "Live Gateway" : "Razorpay Test Mode"}
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-50 border border-amber-200 text-[11px] font-bold text-amber-800">
                      <AlertCircle className="h-3.5 w-3.5" />
                      Gateway Keys Required
                    </span>
                  )}
                </div>

                {paymentConfig && !paymentConfig.online_payments_enabled && paymentMethod !== "COD" && (
                  <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-xs text-amber-900 space-y-1">
                    <p className="font-bold">Online Payment Gateway Not Configured Yet</p>
                    <p>
                      To send real UPI collect requests or accept cards, add your merchant{" "}
                      <code className="font-mono bg-amber-100 px-1 rounded">RAZORPAY_KEY_ID</code>,{" "}
                      <code className="font-mono bg-amber-100 px-1 rounded">RAZORPAY_KEY_SECRET</code>, and{" "}
                      <code className="font-mono bg-amber-100 px-1 rounded">RAZORPAY_WEBHOOK_SECRET</code>{" "}
                      to <code className="font-mono bg-amber-100 px-1 rounded">backend/.env</code>. Or switch to{" "}
                      <button
                        type="button"
                        onClick={() => setPaymentMethod("COD")}
                        className="font-bold underline"
                      >
                        Cash on Delivery
                      </button>
                      .
                    </p>
                  </div>
                )}

                <div className="space-y-2.5">
                  {PAYMENT_METHODS.map((method) => {
                    const Icon = getMethodIcon(method.id);
                    const selected = paymentMethod === method.id;
                    return (
                      <div
                        key={method.id}
                        className={`rounded-xl border transition ${
                          selected
                            ? "border-brand-500 bg-brand-50/40"
                            : "border-slate-200 hover:border-slate-300"
                        }`}
                      >
                        <label className="flex items-start gap-3 p-3.5 cursor-pointer">
                          <input
                            type="radio"
                            name="paymentMethod"
                            checked={selected}
                            onChange={() => {
                              setPaymentMethod(method.id);
                              setUpiError("");
                            }}
                            className="mt-1 accent-brand-500"
                          />
                          <Icon className="h-4 w-4 text-brand-500 shrink-0 mt-0.5" />
                          <div>
                            <p className="text-sm font-bold text-navy-900">
                              {method.label}
                            </p>
                            <p className="text-xs text-slate-500">{method.hint}</p>
                          </div>
                        </label>

                        {method.id === "UPI" && selected && (
                          <div className="px-4 pb-4 pt-1 border-t border-brand-100 space-y-2">
                            <label
                              htmlFor="checkout-upi-id"
                              className="block text-xs font-bold text-navy-800"
                            >
                              Enter your UPI ID (VPA) *
                            </label>
                            <input
                              id="checkout-upi-id"
                              type="text"
                              value={upiId}
                              onChange={(e) => {
                                setUpiId(e.target.value);
                                if (upiError) setUpiError("");
                              }}
                              placeholder="e.g. yourname@okaxis, 9876543210@ybl, name@paytm"
                              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 bg-white text-sm focus:outline-none focus:ring-2 focus:ring-brand-500/20 focus:border-brand-500"
                            />
                            {upiError ? (
                              <p className="text-xs font-medium text-red-600">{upiError}</p>
                            ) : (
                              <p className="text-[11px] text-slate-500">
                                A collect request for{" "}
                                <span className="font-bold text-navy-800">
                                  {formatCurrency(preview.total_amount)}
                                </span>{" "}
                                will be sent to this UPI app. Approve it to complete your order.
                              </p>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Authoritative Server Order Summary */}
            <div className="lg:col-span-5">
              <div className="bg-white border border-slate-200/80 rounded-2xl p-6 shadow-card space-y-5">
                <div className="flex items-start gap-3 pb-4 border-b border-slate-100">
                  <div className="h-10 w-10 rounded-xl bg-brand-50 text-brand-600 flex items-center justify-center shrink-0">
                    <Store className="h-5 w-5" />
                  </div>
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                      Order Summary
                    </p>
                    <h2 className="text-base font-extrabold text-navy-900">
                      {preview.restaurant?.restaurant_name}
                    </h2>
                    {preview.restaurant?.address && (
                      <p className="text-xs text-slate-500">
                        {preview.restaurant.address}
                      </p>
                    )}
                  </div>
                </div>

                <ul className="space-y-2.5 text-sm">
                  {preview.items.map((item) => (
                    <li
                      key={item.menu_id}
                      className="flex items-center justify-between gap-3"
                    >
                      <span className="text-slate-700">
                        <span className="font-bold text-navy-900">
                          {item.quantity}x
                        </span>{" "}
                        {item.food_name}
                        <span className="text-xs text-slate-400 ml-1">
                          ({formatCurrency(item.unit_price)} ea)
                        </span>
                      </span>
                      <span className="font-semibold text-navy-900 tabular-nums">
                        {formatCurrency(item.subtotal)}
                      </span>
                    </li>
                  ))}
                </ul>

                <div className="space-y-2 pt-4 border-t border-slate-100 text-sm">
                  <div className="flex justify-between text-slate-600">
                    <span>Item Subtotal</span>
                    <span className="font-semibold tabular-nums">
                      {formatCurrency(preview.subtotal)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>Delivery Fee</span>
                    <span className="font-semibold tabular-nums">
                      {formatCurrency(preview.delivery_fee)}
                    </span>
                  </div>
                  <div className="flex justify-between text-slate-600">
                    <span>
                      Taxes{" "}
                      {Number(preview.tax_rate) > 0
                        ? `(${(Number(preview.tax_rate) * 100).toFixed(1)}%)`
                        : "(0%)"}
                    </span>
                    <span className="font-semibold tabular-nums">
                      {formatCurrency(preview.tax_amount)}
                    </span>
                  </div>
                  <div className="flex justify-between text-base font-extrabold text-navy-900 pt-3 border-t border-slate-100">
                    <span>Final Total</span>
                    <span className="tabular-nums text-brand-600">
                      {formatCurrency(preview.total_amount)}
                    </span>
                  </div>
                </div>

                <div className="p-3 rounded-xl bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs flex items-start gap-2">
                  <ShieldCheck className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>
                    Funds are held safely in the payment gateway nodal/escrow account, then split between the restaurant, delivery partner, and platform commission.
                  </span>
                </div>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full py-3.5 rounded-xl bg-brand-500 hover:bg-brand-600 disabled:opacity-60 text-white font-bold text-sm transition shadow-sm flex items-center justify-center gap-2"
                >
                  {submitting ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4" />
                  )}
                  {submitting
                    ? paymentMethod === "UPI"
                      ? "Sending UPI Request..."
                      : "Processing..."
                    : paymentMethod === "UPI"
                    ? `Send UPI Request (${formatCurrency(preview.total_amount)})`
                    : paymentMethod === "CARD"
                    ? `Pay via Card (${formatCurrency(preview.total_amount)})`
                    : `Place Order — Cash on Delivery (${formatCurrency(preview.total_amount)})`}
                </button>
              </div>
            </div>
          </form>
        )}
      </div>

      {/* UPI Collect Request Pending Approval Modal */}
      {upiSession && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy-900/60 backdrop-blur-sm">
          <div className="bg-white rounded-3xl border border-slate-200 shadow-2xl w-full max-w-md p-6 text-center space-y-5">
            {upiSession.status === "AWAITING_UPI_APPROVAL" ? (
              <>
                <div className="h-14 w-14 rounded-2xl bg-brand-50 text-brand-600 flex items-center justify-center mx-auto">
                  <Loader2 className="h-7 w-7 animate-spin" />
                </div>
                <div>
                  <h2 className="text-xl font-extrabold text-navy-900">
                    Approve Payment in Your UPI App
                  </h2>
                  <p className="text-sm text-slate-500 mt-1">
                    Request sent to{" "}
                    <span className="font-bold text-navy-900">
                      {upiSession.payment?.upi_vpa_masked}
                    </span>{" "}
                    for{" "}
                    <span className="font-bold text-brand-600">
                      {formatCurrency(upiSession.order?.total_amount)}
                    </span>
                    .
                  </p>
                </div>
                <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-slate-100 text-navy-800 text-sm font-bold tabular-nums">
                  <Clock className="h-4 w-4 text-brand-500" />
                  Expires in {formatTimer(secondsLeft)}
                </div>
                <p className="text-xs text-slate-500 leading-relaxed">
                  Open GPay, PhonePe, Paytm, or BHIM on your phone and enter your UPI PIN to confirm.
                  This page will automatically show <strong>Payment Done</strong> once verified.
                </p>
                <button
                  type="button"
                  onClick={() => {
                    clearTimers();
                    const ord = upiSession.order;
                    setUpiSession(null);
                    navigate(`/customer/orders/${ord.order_id}/confirmation`, {
                      state: { order: ord },
                      replace: true,
                    });
                  }}
                  className="w-full py-2.5 rounded-xl border border-slate-200 text-xs font-bold text-slate-600 hover:bg-slate-50"
                >
                  Check Order Status Later
                </button>
              </>
            ) : (
              <>
                <div className="h-14 w-14 rounded-2xl bg-red-50 text-red-600 flex items-center justify-center mx-auto">
                  <AlertCircle className="h-7 w-7" />
                </div>
                <div>
                  <h2 className="text-xl font-extrabold text-navy-900">
                    Payment Not Completed
                  </h2>
                  <p className="text-sm text-slate-600 mt-1">
                    {upiSession.error}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    const ord = upiSession.order;
                    setUpiSession(null);
                    navigate(`/customer/orders/${ord.order_id}/confirmation`, {
                      state: { order: ord },
                      replace: true,
                    });
                  }}
                  className="w-full py-3 rounded-xl bg-brand-500 text-white text-sm font-bold"
                >
                  View Order Details
                </button>
              </>
            )}
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}
