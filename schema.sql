-- Script de criação do banco 'inf4t' — marketplace 3R
-- Cria as tabelas já no estado final (não é a sequência histórica de ALTERs
-- usada durante o desenvolvimento, e sim o resultado consolidado dela).

CREATE DATABASE IF NOT EXISTS inf4t DEFAULT CHARACTER SET utf8mb4;
USE inf4t;

CREATE TABLE IF NOT EXISTS empresas (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome_empresa VARCHAR(150) NOT NULL,
    cnpj VARCHAR(18) NOT NULL UNIQUE,
    email VARCHAR(150) NOT NULL UNIQUE,
    senha VARCHAR(255) NOT NULL,
    telefone VARCHAR(20),
    cidade VARCHAR(100) DEFAULT 'Sapiranga',
    estado CHAR(2),
    segmento VARCHAR(100),
    data_cadastro DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS categorias (
    id INT AUTO_INCREMENT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL UNIQUE,
    descricao VARCHAR(255)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS materiais (
    id INT AUTO_INCREMENT PRIMARY KEY,
    empresa_id INT NOT NULL,
    categoria_id INT NOT NULL,
    titulo VARCHAR(150) NOT NULL,
    descricao TEXT,
    quantidade DECIMAL(10,2) NOT NULL,
    unidade VARCHAR(20) NOT NULL,
    foto VARCHAR(255),
    status ENUM('disponivel', 'reservado', 'concluido') DEFAULT 'disponivel',
    data_publicacao DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (empresa_id) REFERENCES empresas(id) ON DELETE CASCADE,
    FOREIGN KEY (categoria_id) REFERENCES categorias(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS interesses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    material_id INT NOT NULL,
    empresa_interessada_id INT NOT NULL,
    mensagem TEXT,
    status ENUM('pendente', 'aceito', 'recusado') DEFAULT 'pendente',
    data_interesse DATETIME DEFAULT CURRENT_TIMESTAMP,
    visualizado BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (material_id) REFERENCES materiais(id) ON DELETE CASCADE,
    FOREIGN KEY (empresa_interessada_id) REFERENCES empresas(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS mensagens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    remetente_id INT NOT NULL,
    destinatario_id INT NOT NULL,
    conteudo TEXT NOT NULL,
    data_envio DATETIME DEFAULT CURRENT_TIMESTAMP,
    lida BOOLEAN DEFAULT FALSE,
    FOREIGN KEY (remetente_id) REFERENCES empresas(id) ON DELETE CASCADE,
    FOREIGN KEY (destinatario_id) REFERENCES empresas(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Categorias iniciais
INSERT IGNORE INTO categorias (nome, descricao) VALUES
('Metal', 'Sucata metálica, aparas e retalhos de metal'),
('Plástico', 'Sobras e resíduos plásticos industriais'),
('Madeira', 'Retalhos, pallets e sobras de madeira'),
('Papel e Papelão', 'Aparas de papel e papelão'),
('Vidro', 'Cacos e sobras de vidro'),
('Têxtil', 'Retalhos e sobras de tecido'),
('Eletrônico', 'Componentes e sucata eletrônica'),
('Outros', 'Materiais que não se encaixam nas categorias acima');
