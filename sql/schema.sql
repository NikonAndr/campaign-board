-- System zarządzania zadaniami zespołu marketingu (PostgreSQL)

-- ---------------------------------------------------------------- tabele

CREATE TABLE users (
    id            INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name          VARCHAR(100) NOT NULL CHECK (length(trim(name)) > 0),
    email         VARCHAR(255) NOT NULL UNIQUE
                  CHECK (email = lower(email) AND email LIKE '%_@_%'),
    password_hash VARCHAR(255) NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE
);

CREATE TABLE team_members (
    user_id    INT         PRIMARY KEY REFERENCES users (id),
    role       VARCHAR(10) NOT NULL DEFAULT 'member'
               CHECK (role IN ('admin', 'member')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_active  BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE TABLE boards (
    id          INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name        VARCHAR(100) NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
    description TEXT,
    archived_at TIMESTAMPTZ,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    is_active   BOOLEAN      NOT NULL DEFAULT TRUE
);

CREATE TABLE tasks (
    id          INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    board_id    INT          NOT NULL REFERENCES boards (id),
    title       VARCHAR(200) NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT,
    status      VARCHAR(20)  NOT NULL DEFAULT 'todo'
                CHECK (status IN ('todo', 'in_progress', 'review', 'done')),
    priority    VARCHAR(10)  NOT NULL DEFAULT 'medium'
                CHECK (priority IN ('low', 'medium', 'high')),
    due_date    DATE,
    archived_at TIMESTAMPTZ,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
    -- RB.03: archiwizować można tylko zadanie w statusie "done"
    CONSTRAINT archived_only_done
        CHECK (archived_at IS NULL OR status = 'done')
);

CREATE TABLE assignments (
    task_id    INT         NOT NULL REFERENCES tasks (id) ON DELETE CASCADE,
    user_id    INT         NOT NULL REFERENCES users (id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (task_id, user_id)
);

CREATE TABLE labels (
    id         INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       VARCHAR(50) NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
    color      CHAR(7)     NOT NULL DEFAULT '#888888' CHECK (color ~ '^#[0-9a-fA-F]{6}$'),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_active  BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE TABLE task_labels (
    task_id    INT         NOT NULL REFERENCES tasks (id) ON DELETE CASCADE,
    label_id   INT         NOT NULL REFERENCES labels (id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (task_id, label_id)
);

CREATE TABLE comments (
    id         INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    task_id    INT         NOT NULL REFERENCES tasks (id),
    author_id  INT         NOT NULL REFERENCES users (id),
    content    TEXT        NOT NULL CHECK (length(trim(content)) > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    is_active  BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE INDEX ON tasks (board_id, status);
CREATE INDEX ON assignments (user_id);
CREATE INDEX ON task_labels (label_id);
CREATE INDEX ON comments (task_id);

-- ---------------------------------------------------------------- updated_at

CREATE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER team_members_updated_at BEFORE UPDATE ON team_members
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER boards_updated_at BEFORE UPDATE ON boards
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER tasks_updated_at BEFORE UPDATE ON tasks
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER labels_updated_at BEFORE UPDATE ON labels
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER comments_updated_at BEFORE UPDATE ON comments
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ---------------------------------------------------------------- widoki

-- Aktywne, niezarchiwizowane zadania z wyliczoną flagą zaległości (RB.04)
CREATE VIEW v_active_tasks AS
SELECT t.*,
       COALESCE(t.due_date < CURRENT_DATE AND t.status <> 'done', FALSE) AS is_overdue
FROM tasks t
JOIN boards b ON b.id = t.board_id
WHERE t.is_active AND t.archived_at IS NULL
  AND b.is_active AND b.archived_at IS NULL;

-- Podsumowanie tablic (HU.06)
CREATE VIEW v_board_summary AS
SELECT b.id AS board_id,
       b.name,
       COUNT(t.id) FILTER (WHERE t.status = 'todo')        AS todo,
       COUNT(t.id) FILTER (WHERE t.status = 'in_progress') AS in_progress,
       COUNT(t.id) FILTER (WHERE t.status = 'review')      AS review,
       COUNT(t.id) FILTER (WHERE t.status = 'done')        AS done,
       COUNT(t.id) FILTER (WHERE t.is_overdue)             AS overdue
FROM boards b
LEFT JOIN v_active_tasks t ON t.board_id = b.id
WHERE b.is_active AND b.archived_at IS NULL
GROUP BY b.id, b.name;

-- Obciążenie członków zespołu (HU.06)
CREATE VIEW v_workload AS
SELECT u.id AS user_id,
       u.name,
       COUNT(t.id)                             AS task_count,
       COUNT(t.id) FILTER (WHERE t.is_overdue) AS overdue
FROM team_members m
JOIN users u              ON u.id = m.user_id
LEFT JOIN assignments a   ON a.user_id = u.id
LEFT JOIN v_active_tasks t ON t.id = a.task_id
WHERE m.is_active AND u.is_active
GROUP BY u.id, u.name;

-- ---------------------------------------------------------------- procedury

CREATE FUNCTION is_admin(p_user INT) RETURNS boolean AS $$
    SELECT EXISTS (SELECT 1 FROM team_members
                   WHERE user_id = p_user AND role = 'admin' AND is_active);
$$ LANGUAGE sql STABLE;

-- T.03 Dodanie członka zespołu (HU.02)
CREATE PROCEDURE add_member(p_admin INT, p_email VARCHAR) AS $$
DECLARE
    v_id INT;
BEGIN
    IF NOT is_admin(p_admin) THEN
        RAISE EXCEPTION 'Brak uprawnień administratora' USING ERRCODE = 'insufficient_privilege';
    END IF;
    SELECT id INTO v_id FROM users WHERE email = lower(p_email) AND is_active;
    IF v_id IS NULL THEN
        RAISE EXCEPTION 'Nie istnieje konto o adresie %', p_email USING ERRCODE = 'no_data_found';
    END IF;
    IF EXISTS (SELECT 1 FROM team_members WHERE user_id = v_id AND is_active) THEN
        RAISE EXCEPTION 'Użytkownik jest już członkiem zespołu' USING ERRCODE = 'unique_violation';
    END IF;
    -- osoba usunięta wcześniej wraca do zespołu jako zwykły członek
    INSERT INTO team_members (user_id) VALUES (v_id)
    ON CONFLICT (user_id) DO UPDATE SET is_active = TRUE, role = 'member';
END;
$$ LANGUAGE plpgsql;

-- T.05 Usunięcie członka zespołu (RB.02)
CREATE PROCEDURE remove_member(p_admin INT, p_user INT) AS $$
BEGIN
    IF NOT is_admin(p_admin) THEN
        RAISE EXCEPTION 'Brak uprawnień administratora' USING ERRCODE = 'insufficient_privilege';
    END IF;
    IF p_admin = p_user THEN
        RAISE EXCEPTION 'Administrator nie może usunąć samego siebie';
    END IF;
    UPDATE team_members SET is_active = FALSE
    WHERE user_id = p_user AND is_active;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Użytkownik nie jest członkiem zespołu' USING ERRCODE = 'no_data_found';
    END IF;
    DELETE FROM assignments a
    USING tasks t
    WHERE a.task_id = t.id
      AND a.user_id = p_user
      AND t.archived_at IS NULL;
END;
$$ LANGUAGE plpgsql;

-- T.14 Archiwizacja zadania (RB.03)
CREATE PROCEDURE archive_task(p_task INT) AS $$
BEGIN
    UPDATE tasks SET archived_at = now()
    WHERE id = p_task AND is_active AND archived_at IS NULL AND status = 'done';
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Zarchiwizować można tylko aktywne zadanie w statusie Gotowe';
    END IF;
END;
$$ LANGUAGE plpgsql;
