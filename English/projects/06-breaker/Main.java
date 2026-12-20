import java.util.*;

// Discrete-event simulator. All times are fake milliseconds. No threads or network calls.
public class Main {
    enum State { CLOSED, OPEN, HALF_OPEN }
    enum Outcome { RUNNING, OK, ERROR, TIMEOUT, BUSY, SHORT_CIRCUIT }

    static final class Call {
        final long epoch, due;
        final Outcome result;
        Outcome status;
        Call(long epoch, long due, Outcome result) {
            this.epoch = epoch;
            this.due = due;
            this.result = result;
            status = Outcome.RUNNING;
        }
        Call(Outcome rejection) {
            this(-1, -1, rejection);
            status = rejection;
        }
    }

    // Each dependency owns its own permits, failure count and cooldown.
    static final class Breaker {
        final int capacity, threshold;
        final long timeout, cooldown;
        private final List<Call> pending = new ArrayList<>();
        private long now, openedAt, epoch;
        private int failures;
        private State state = State.CLOSED;

        Breaker(int capacity, int threshold, long timeout, long cooldown) {
            if (capacity < 1 || threshold < 1 || timeout < 1 || cooldown < 1)
                throw new IllegalArgumentException("Settings must be positive");
            this.capacity = capacity;
            this.threshold = threshold;
            this.timeout = timeout;
            this.cooldown = cooldown;
        }

        Call start(long duration, boolean succeeds) {
            if (duration <= 0) throw new IllegalArgumentException("Duration must be positive");
            long due = Math.addExact(now, Math.min(timeout, duration));
            if (state == State.HALF_OPEN ||
                    (state == State.OPEN && now - openedAt < cooldown))
                return new Call(Outcome.SHORT_CIRCUIT);
            if (pending.size() >= capacity) return new Call(Outcome.BUSY);
            if (state == State.OPEN) state = State.HALF_OPEN;
            // Completion exactly on the deadline is considered successful if the caller succeeds.
            Outcome result = duration > timeout ? Outcome.TIMEOUT :
                             succeeds ? Outcome.OK : Outcome.ERROR;
            Call c = new Call(epoch, due, result);
            pending.add(c);
            return c;
        }

        void advance(long millis) {
            if (millis < 0) throw new IllegalArgumentException("Clock cannot go backwards");
            long target = Math.addExact(now, millis);
            // Stable sort processes ties in submission order.
            pending.sort(Comparator.comparingLong(c -> c.due));
            while (!pending.isEmpty() && pending.get(0).due <= target) {
                Call c = pending.remove(0);
                now = c.due;
                c.status = c.result;
                // A late completion frees its slot but cannot change a newer breaker's state.
                if (c.epoch != epoch) continue;
                if (c.status == Outcome.OK) {
                    failures = 0;
                    state = State.CLOSED;
                } else if (state == State.HALF_OPEN || ++failures >= threshold) {
                    state = State.OPEN;
                    openedAt = now;
                    failures = 0;
                    epoch++;
                }
            }
            now = target;
        }

        String snapshot() {
            return "t=" + now + " " + state + " slots=" + pending.size() + "/" + capacity;
        }
    }

    static void demo() {
        Breaker courier = new Breaker(2, 2, 100, 500);
        Breaker books = new Breaker(1, 2, 100, 500);
        Call slow = courier.start(220, true);
        Call failed = courier.start(30, false);
        Call search = books.start(20, true);
        System.out.println(courier.snapshot() + " third=" + courier.start(5, true).status);
        courier.advance(100);
        books.advance(100);
        System.out.println(courier.snapshot() + " first=" + failed.status + " next=" + slow.status);
        System.out.println("Search=" + search.status + " courier=" + courier.start(5, true).status);
        courier.advance(500);
        Call probe = courier.start(40, true);
        System.out.println(courier.snapshot() + " extra=" + courier.start(10, true).status);
        courier.advance(40);
        System.out.println(courier.snapshot() + " probe=" + probe.status);
    }

    static int checks;
    static void check(boolean ok) {
        if (!ok) throw new AssertionError("Failed check " + (checks + 1));
        checks++;
    }
    static void invalid(Runnable action) {
        try { action.run(); }
        catch (IllegalArgumentException ex) { checks++; return; }
        throw new AssertionError("Expected invalid input");
    }
    static void test() {
        invalid(() -> new Breaker(0, 1, 20, 50));
        Breaker b = new Breaker(2, 2, 100, 500);
        invalid(() -> b.start(0, false));
        invalid(() -> b.advance(-1));
        Call slow = b.start(101, true);
        Call quick = b.start(10, false);
        check(b.start(1, true).status == Outcome.BUSY);
        b.advance(10);
        check(quick.status == Outcome.ERROR && b.failures == 1 && b.state == State.CLOSED);
        b.advance(90);
        check(slow.status == Outcome.TIMEOUT && b.state == State.OPEN && b.pending.isEmpty());
        b.advance(499);
        check(b.start(1, true).status == Outcome.SHORT_CIRCUIT);
        b.advance(1);
        Call bad = b.start(1, false);
        check(b.state == State.HALF_OPEN && b.start(1, true).status == Outcome.SHORT_CIRCUIT);
        b.advance(1);
        check(bad.status == Outcome.ERROR && b.state == State.OPEN);
        b.advance(500);
        Call boundary = b.start(100, true);
        b.advance(100);
        check(boundary.status == Outcome.OK && b.state == State.CLOSED);
        b.start(5, false);
        b.start(7, true);
        b.advance(7);
        check(b.failures == 0 && b.pending.isEmpty());
        Breaker separate = new Breaker(2, 1, 100, 10);
        separate.start(50, true);
        separate.start(5, false);
        separate.advance(5);
        check(separate.state == State.OPEN && b.state == State.CLOSED);
        separate.advance(10);
        separate.start(60, false);
        separate.advance(35);
        check(separate.state == State.HALF_OPEN);
        separate.advance(25);
        check(separate.state == State.OPEN);
        System.out.println("PASS " + checks + " checks");
    }
    public static void main(String[] args) {
        if (args.length != 1) throw new IllegalArgumentException("Use --demo or --test");
        switch (args[0]) {
            case "--demo" -> demo();
            case "--test" -> test();
            default -> throw new IllegalArgumentException("Use --demo or --test");
        }
    }
}
