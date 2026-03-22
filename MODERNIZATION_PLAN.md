# Legacy Application Modernization Plan
## From: Java 8 + Struts + JSP + DB2 + XSLT
## To: Spring Boot + PostgreSQL + Modern Stack

---

## Executive Summary

This document outlines a comprehensive plan to modernize a legacy Java application to a modern Spring Boot architecture with PostgreSQL database.

### Current Technology Stack
- **Backend Framework**: Struts (Action-based MVC)
- **View Layer**: JSP (JavaServer Pages)
- **Java Version**: Java 8
- **Database**: IBM DB2
- **PDF Generation**: XSLT transformations
- **Build Tool**: Likely Maven/Ant

### Target Technology Stack
- **Backend Framework**: Spring Boot 3.x
- **Java Version**: Java 17+ (LTS)
- **Database**: PostgreSQL 15+
- **ORM**: Spring Data JPA with Hibernate
- **View Layer**: Thymeleaf / REST API + React/Angular
- **PDF Generation**: Apache PDFBox / iText / Flying Saucer
- **Build Tool**: Maven/Gradle
- **Security**: Spring Security
- **Testing**: JUnit 5, Mockito, TestContainers

---

## Phase 1: Assessment & Planning (2-3 weeks)

### 1.1 Application Analysis
**Objective**: Understand the current application architecture

#### Tasks:
- **Inventory all Struts Actions**
  - Document all Action classes and their mappings
  - Identify business logic in Actions (to be moved to Services)
  - Map URL patterns to functionality

- **Analyze JSP Pages**
  - Count and categorize JSP pages
  - Identify custom tags and tag libraries
  - Document JSTL usage and scriptlets
  - Identify shared components/includes

- **Database Schema Analysis**
  - Export DB2 schema (DDL)
  - Document all tables, views, stored procedures
  - Identify DB2-specific features (sequences, triggers)
  - Map relationships and constraints

- **Dependency Audit**
  - List all third-party libraries
  - Identify deprecated dependencies
  - Check for security vulnerabilities
  - Find Spring Boot equivalents

- **XSLT PDF Generation Review**
  - Document all XSLT templates
  - Identify PDF generation patterns
  - Evaluate modern alternatives

### 1.2 Risk Assessment

#### High-Risk Areas:
1. **Data Migration**: DB2 to PostgreSQL data type differences
2. **Business Logic**: Logic embedded in JSP scriptlets
3. **Stored Procedures**: DB2-specific SQL and procedures
4. **Custom Tags**: Struts/JSP custom tag libraries
5. **Session Management**: Struts session handling differences

#### Mitigation Strategies:
- Parallel run strategy (old and new systems)
- Comprehensive testing at each phase
- Incremental migration approach
- Rollback plans for each phase

---

## Phase 2: Infrastructure Setup (1-2 weeks)

### 2.1 Development Environment

#### Spring Boot Project Setup
```bash
# Using Spring Initializr
- Spring Boot: 3.2.x
- Java: 17
- Dependencies:
  - Spring Web
  - Spring Data JPA
  - PostgreSQL Driver
  - Spring Security
  - Thymeleaf (if server-side rendering)
  - Lombok
  - Validation
  - Actuator
```

#### Project Structure
```
modernized-app/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/company/app/
│   │   │       ├── config/          # Configuration classes
│   │   │       ├── controller/      # REST/MVC Controllers
│   │   │       ├── service/         # Business logic
│   │   │       ├── repository/      # Data access
│   │   │       ├── model/           # Domain entities
│   │   │       ├── dto/             # Data Transfer Objects
│   │   │       ├── mapper/          # Entity-DTO mappers
│   │   │       ├── exception/       # Custom exceptions
│   │   │       └── util/            # Utilities
│   │   └── resources/
│   │       ├── application.yml
│   │       ├── application-dev.yml
│   │       ├── application-prod.yml
│   │       ├── db/migration/        # Flyway/Liquibase scripts
│   │       ├── templates/           # Thymeleaf templates
│   │       └── static/              # CSS, JS, images
│   └── test/
│       └── java/
├── docker/
│   ├── docker-compose.yml
│   └── Dockerfile
├── docs/
│   └── api/                         # API documentation
├── pom.xml / build.gradle
└── README.md
```

### 2.2 Database Setup

#### PostgreSQL Installation
```yaml
# docker-compose.yml
version: '3.8'
services:
  postgres:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: modernized_app
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD: secure_password
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./init-scripts:/docker-entrypoint-initdb.d

volumes:
  postgres_data:
```

#### Database Migration Tools
- **Flyway** or **Liquibase** for version-controlled schema migrations
- Scripts to convert DB2 DDL to PostgreSQL DDL

### 2.3 CI/CD Pipeline

#### GitHub Actions / Jenkins Pipeline
```yaml
# .github/workflows/ci.yml
name: CI/CD Pipeline
on: [push, pull_request]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      - name: Set up JDK 17
        uses: actions/setup-java@v3
        with:
          java-version: '17'
      - name: Build with Maven
        run: mvn clean install
      - name: Run tests
        run: mvn test
      - name: SonarQube analysis
        run: mvn sonar:sonar
```

---

## Phase 3: Database Migration (3-4 weeks)

### 3.1 Schema Conversion

#### DB2 to PostgreSQL Mapping

| DB2 Type | PostgreSQL Type | Notes |
|----------|----------------|-------|
| INTEGER | INTEGER | Direct mapping |
| SMALLINT | SMALLINT | Direct mapping |
| BIGINT | BIGINT | Direct mapping |
| DECIMAL(p,s) | NUMERIC(p,s) | Direct mapping |
| REAL | REAL | Direct mapping |
| DOUBLE | DOUBLE PRECISION | Direct mapping |
| CHAR(n) | CHAR(n) | Direct mapping |
| VARCHAR(n) | VARCHAR(n) | Direct mapping |
| CLOB | TEXT | PostgreSQL TEXT is unlimited |
| BLOB | BYTEA | Binary data |
| DATE | DATE | Direct mapping |
| TIME | TIME | Direct mapping |
| TIMESTAMP | TIMESTAMP | Direct mapping |
| GRAPHIC(n) | VARCHAR(n) | Unicode strings |
| VARGRAPHIC(n) | VARCHAR(n) | Unicode strings |

#### Conversion Script Template
```sql
-- DB2 Original
CREATE TABLE EMPLOYEE (
    EMP_ID INTEGER NOT NULL GENERATED ALWAYS AS IDENTITY,
    FIRST_NAME VARCHAR(50),
    LAST_NAME VARCHAR(50),
    HIRE_DATE DATE,
    SALARY DECIMAL(10,2),
    PRIMARY KEY (EMP_ID)
);

-- PostgreSQL Converted
CREATE TABLE employee (
    emp_id SERIAL PRIMARY KEY,
    first_name VARCHAR(50),
    last_name VARCHAR(50),
    hire_date DATE,
    salary NUMERIC(10,2)
);
```

### 3.2 Data Migration Strategy

#### Option 1: ETL Tool (Recommended for large datasets)
- **Talend Open Studio**
- **Apache NiFi**
- **Pentaho Data Integration**

#### Option 2: Custom Migration Scripts
```java
// Spring Batch job for data migration
@Configuration
public class DataMigrationConfig {
    
    @Bean
    public Job migrateDataJob(JobBuilderFactory jobs, Step migrateEmployeeStep) {
        return jobs.get("migrateDataJob")
            .start(migrateEmployeeStep)
            .build();
    }
    
    @Bean
    public Step migrateEmployeeStep(StepBuilderFactory steps,
                                     ItemReader<Employee> db2Reader,
                                     ItemWriter<Employee> postgresWriter) {
        return steps.get("migrateEmployeeStep")
            .<Employee, Employee>chunk(1000)
            .reader(db2Reader)
            .processor(employeeProcessor())
            .writer(postgresWriter)
            .build();
    }
}
```

#### Option 3: Database Link (for gradual migration)
- Use foreign data wrappers (FDW) in PostgreSQL
- Access DB2 data from PostgreSQL during transition

### 3.3 Stored Procedures Migration

#### Strategy:
1. **Analyze**: Document all DB2 stored procedures
2. **Categorize**: 
   - Simple logic → Move to Java Service layer
   - Complex logic → Rewrite as PostgreSQL functions
   - Batch operations → Use Spring Batch
3. **Convert**: DB2 SQL PL to PostgreSQL PL/pgSQL

```sql
-- DB2 Stored Procedure
CREATE PROCEDURE calculate_bonus(IN emp_id INT, OUT bonus DECIMAL(10,2))
LANGUAGE SQL
BEGIN
    SELECT salary * 0.1 INTO bonus
    FROM employee
    WHERE employee_id = emp_id;
END;

-- PostgreSQL Function
CREATE OR REPLACE FUNCTION calculate_bonus(emp_id INT)
RETURNS NUMERIC(10,2) AS $$
DECLARE
    bonus NUMERIC(10,2);
BEGIN
    SELECT salary * 0.1 INTO bonus
    FROM employee
    WHERE employee_id = emp_id;
    RETURN bonus;
END;
$$ LANGUAGE plpgsql;

-- Better: Move to Java Service
@Service
public class BonusService {
    public BigDecimal calculateBonus(Integer empId) {
        Employee emp = employeeRepository.findById(empId)
            .orElseThrow(() -> new NotFoundException("Employee not found"));
        return emp.getSalary().multiply(new BigDecimal("0.1"));
    }
}
```

---

## Phase 4: Backend Migration (6-8 weeks)

### 4.1 Struts to Spring MVC/REST Conversion

#### Struts Action → Spring Controller

**Before (Struts Action):**
```java
public class EmployeeAction extends Action {
    public ActionForward execute(ActionMapping mapping,
                                ActionForm form,
                                HttpServletRequest request,
                                HttpServletResponse response) {
        EmployeeForm empForm = (EmployeeForm) form;
        
        // Business logic (BAD - should be in service)
        EmployeeDAO dao = new EmployeeDAO();
        Employee emp = dao.findById(empForm.getId());
        
        request.setAttribute("employee", emp);
        return mapping.findForward("success");
    }
}
```

**After (Spring Controller):**
```java
@RestController
@RequestMapping("/api/employees")
public class EmployeeController {
    
    private final EmployeeService employeeService;
    
    @Autowired
    public EmployeeController(EmployeeService employeeService) {
        this.employeeService = employeeService;
    }
    
    @GetMapping("/{id}")
    public ResponseEntity<EmployeeDTO> getEmployee(@PathVariable Long id) {
        EmployeeDTO employee = employeeService.findById(id);
        return ResponseEntity.ok(employee);
    }
    
    @PostMapping
    public ResponseEntity<EmployeeDTO> createEmployee(
            @Valid @RequestBody EmployeeDTO employeeDTO) {
        EmployeeDTO created = employeeService.create(employeeDTO);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
    
    @PutMapping("/{id}")
    public ResponseEntity<EmployeeDTO> updateEmployee(
            @PathVariable Long id,
            @Valid @RequestBody EmployeeDTO employeeDTO) {
        EmployeeDTO updated = employeeService.update(id, employeeDTO);
        return ResponseEntity.ok(updated);
    }
    
    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteEmployee(@PathVariable Long id) {
        employeeService.delete(id);
        return ResponseEntity.noContent().build();
    }
}
```

### 4.2 Service Layer Pattern

```java
@Service
@Transactional
public class EmployeeService {
    
    private final EmployeeRepository employeeRepository;
    private final EmployeeMapper employeeMapper;
    
    @Autowired
    public EmployeeService(EmployeeRepository employeeRepository,
                          EmployeeMapper employeeMapper) {
        this.employeeRepository = employeeRepository;
        this.employeeMapper = employeeMapper;
    }
    
    @Transactional(readOnly = true)
    public EmployeeDTO findById(Long id) {
        Employee employee = employeeRepository.findById(id)
            .orElseThrow(() -> new ResourceNotFoundException("Employee not found"));
        return employeeMapper.toDTO(employee);
    }
    
    public EmployeeDTO create(EmployeeDTO employeeDTO) {
        Employee employee = employeeMapper.toEntity(employeeDTO);
        Employee saved = employeeRepository.save(employee);
        return employeeMapper.toDTO(saved);
    }
    
    public EmployeeDTO update(Long id, EmployeeDTO employeeDTO) {
        Employee existing = employeeRepository.findById(id)
            .orElseThrow(() -> new ResourceNotFoundException("Employee not found"));
        
        employeeMapper.updateEntity(employeeDTO, existing);
        Employee updated = employeeRepository.save(existing);
        return employeeMapper.toDTO(updated);
    }
    
    public void delete(Long id) {
        if (!employeeRepository.existsById(id)) {
            throw new ResourceNotFoundException("Employee not found");
        }
        employeeRepository.deleteById(id);
    }
}
```

### 4.3 Repository Layer (Spring Data JPA)

```java
@Repository
public interface EmployeeRepository extends JpaRepository<Employee, Long> {
    
    List<Employee> findByLastName(String lastName);
    
    @Query("SELECT e FROM Employee e WHERE e.salary > :minSalary")
    List<Employee> findHighEarners(@Param("minSalary") BigDecimal minSalary);
    
    @Query(value = "SELECT * FROM employee WHERE hire_date > :date", 
           nativeQuery = true)
    List<Employee> findRecentHires(@Param("date") LocalDate date);
}
```

### 4.4 Entity Mapping

```java
@Entity
@Table(name = "employee")
@Data
@NoArgsConstructor
@AllArgsConstructor
public class Employee {
    
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "emp_id")
    private Long id;
    
    @Column(name = "first_name", length = 50)
    private String firstName;
    
    @Column(name = "last_name", length = 50, nullable = false)
    private String lastName;
    
    @Column(name = "hire_date")
    private LocalDate hireDate;
    
    @Column(name = "salary", precision = 10, scale = 2)
    private BigDecimal salary;
    
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;
    
    @CreatedDate
    @Column(name = "created_at", updatable = false)
    private LocalDateTime createdAt;
    
    @LastModifiedDate
    @Column(name = "updated_at")
    private LocalDateTime updatedAt;
}
```

### 4.5 DTO Pattern

```java
@Data
@Builder
public class EmployeeDTO {
    private Long id;
    
    @NotBlank(message = "First name is required")
    @Size(max = 50)
    private String firstName;
    
    @NotBlank(message = "Last name is required")
    @Size(max = 50)
    private String lastName;
    
    @PastOrPresent(message = "Hire date cannot be in the future")
    private LocalDate hireDate;
    
    @DecimalMin(value = "0.0", inclusive = false)
    private BigDecimal salary;
    
    private Long departmentId;
    private String departmentName;
}
```

### 4.6 MapStruct Mapper

```java
@Mapper(componentModel = "spring")
public interface EmployeeMapper {
    
    @Mapping(source = "department.id", target = "departmentId")
    @Mapping(source = "department.name", target = "departmentName")
    EmployeeDTO toDTO(Employee employee);
    
    @Mapping(target = "department", ignore = true)
    @Mapping(target = "createdAt", ignore = true)
    @Mapping(target = "updatedAt", ignore = true)
    Employee toEntity(EmployeeDTO dto);
    
    @Mapping(target = "id", ignore = true)
    @Mapping(target = "department", ignore = true)
    @Mapping(target = "createdAt", ignore = true)
    @Mapping(target = "updatedAt", ignore = true)
    void updateEntity(EmployeeDTO dto, @MappingTarget Employee entity);
}
```

---

## Phase 5: Frontend Migration (4-6 weeks)

### 5.1 JSP to Modern Frontend Options

#### Option A: Thymeleaf (Server-Side Rendering)
**Best for**: Applications with simple UI, SEO requirements

```html
<!-- JSP (Old) -->
<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ taglib uri="http://struts.apache.org/tags-html" prefix="html" %>
<html:form action="/employee">
    <html:text property="firstName" />
    <html:text property="lastName" />
    <html:submit value="Save" />
</html:form>

<!-- Thymeleaf (New) -->
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<head>
    <title>Employee Form</title>
</head>
<body>
    <form th:action="@{/employees}" th:object="${employee}" method="post">
        <input type="text" th:field="*{firstName}" />
        <span th:if="${#fields.hasErrors('firstName')}" 
              th:errors="*{firstName}"></span>
        
        <input type="text" th:field="*{lastName}" />
        <span th:if="${#fields.hasErrors('lastName')}" 
              th:errors="*{lastName}"></span>
        
        <button type="submit">Save</button>
    </form>
</body>
</html>
```

#### Option B: React SPA (Single Page Application)
**Best for**: Modern, interactive UIs

```javascript
// React Component
import React, { useState, useEffect } from 'react';
import axios from 'axios';

const EmployeeForm = ({ employeeId }) => {
    const [employee, setEmployee] = useState({
        firstName: '',
        lastName: '',
        salary: ''
    });
    const [errors, setErrors] = useState({});

    useEffect(() => {
        if (employeeId) {
            axios.get(`/api/employees/${employeeId}`)
                .then(response => setEmployee(response.data))
                .catch(error => console.error(error));
        }
    }, [employeeId]);

    const handleSubmit = async (e) => {
        e.preventDefault();
        try {
            const response = employeeId
                ? await axios.put(`/api/employees/${employeeId}`, employee)
                : await axios.post('/api/employees', employee);
            // Handle success
        } catch (error) {
            if (error.response?.data?.errors) {
                setErrors(error.response.data.errors);
            }
        }
    };

    return (
        <form onSubmit={handleSubmit}>
            <input
                type="text"
                value={employee.firstName}
                onChange={(e) => setEmployee({...employee, firstName: e.target.value})}
                placeholder="First Name"
            />
            {errors.firstName && <span>{errors.firstName}</span>}
            
            <input
                type="text"
                value={employee.lastName}
                onChange={(e) => setEmployee({...employee, lastName: e.target.value})}
                placeholder="Last Name"
            />
            {errors.lastName && <span>{errors.lastName}</span>}
            
            <button type="submit">Save</button>
        </form>
    );
};

export default EmployeeForm;
```

#### Option C: Angular SPA
**Best for**: Enterprise applications, TypeScript preference

```typescript
// employee.component.ts
import { Component, OnInit } from '@angular/core';
import { FormBuilder, FormGroup, Validators } from '@angular/forms';
import { EmployeeService } from './employee.service';

@Component({
    selector: 'app-employee-form',
    templateUrl: './employee-form.component.html'
})
export class EmployeeFormComponent implements OnInit {
    employeeForm: FormGroup;
    
    constructor(
        private fb: FormBuilder,
        private employeeService: EmployeeService
    ) {}
    
    ngOnInit() {
        this.employeeForm = this.fb.group({
            firstName: ['', [Validators.required, Validators.maxLength(50)]],
            lastName: ['', [Validators.required, Validators.maxLength(50)]],
            salary: ['', [Validators.required, Validators.min(0)]]
        });
    }
    
    onSubmit() {
        if (this.employeeForm.valid) {
            this.employeeService.createEmployee(this.employeeForm.value)
                .subscribe(
                    response => console.log('Success', response),
                    error => console.error('Error', error)
                );
        }
    }
}
```

### 5.2 PDF Generation Migration

#### XSLT to Modern Libraries

**Option 1: Flying Saucer (HTML/CSS to PDF)**
```java
@Service
public class PdfGenerationService {
    
    public byte[] generateEmployeeReport(Long employeeId) throws IOException {
        EmployeeDTO employee = employeeService.findById(employeeId);
        
        // Generate HTML using Thymeleaf
        Context context = new Context();
        context.setVariable("employee", employee);
        String html = templateEngine.process("employee-report", context);
        
        // Convert HTML to PDF
        ByteArrayOutputStream outputStream = new ByteArrayOutputStream();
        ITextRenderer renderer = new ITextRenderer();
        renderer.setDocumentFromString(html);
        renderer.layout();
        renderer.createPDF(outputStream);
        
        return outputStream.toByteArray();
    }
}
```

**Option 2: Apache PDFBox (Programmatic PDF)**
```java
@Service
public class PdfGenerationService {
    
    public byte[] generateEmployeeReport(Long employeeId) throws IOException {
        EmployeeDTO employee = employeeService.findById(employeeId);
        
        try (PDDocument document = new PDDocument()) {
            PDPage page = new PDPage();
            document.addPage(page);
            
            try (PDPageContentStream contentStream = 
                    new PDPageContentStream(document, page)) {
                contentStream.beginText();
                contentStream.setFont(PDType1Font.HELVETICA_BOLD, 16);
                contentStream.newLineAtOffset(50, 750);
                contentStream.showText("Employee Report");
                contentStream.newLineAtOffset(0, -30);
                contentStream.setFont(PDType1Font.HELVETICA, 12);
                contentStream.showText("Name: " + employee.getFirstName() + 
                                      " " + employee.getLastName());
                contentStream.endText();
            }
            
            ByteArrayOutputStream outputStream = new ByteArrayOutputStream();
            document.save(outputStream);
            return outputStream.toByteArray();
        }
    }
}
```

**Option 3: iText (Commercial/AGPL)**
```java
@Service
public class PdfGenerationService {
    
    public byte[] generateEmployeeReport(Long employeeId) throws IOException {
        EmployeeDTO employee = employeeService.findById(employeeId);
        
        ByteArrayOutputStream outputStream = new ByteArrayOutputStream();
        PdfWriter writer = new PdfWriter(outputStream);
        PdfDocument pdf = new PdfDocument(writer);
        Document document = new Document(pdf);
        
        document.add(new Paragraph("Employee Report")
            .setFontSize(16)
            .setBold());
        document.add(new Paragraph("Name: " + employee.getFirstName() + 
                                  " " + employee.getLastName()));
        document.add(new Paragraph("Salary: $" + employee.getSalary()));
        
        document.close();
        return outputStream.toByteArray();
    }
}
```

### 5.3 Security Migration

#### Struts Security → Spring Security

```java
@Configuration
@EnableWebSecurity
public class SecurityConfig {
    
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .requestMatchers("/api/admin/**").hasRole("ADMIN")
                .requestMatchers("/api/**").authenticated()
            )
            .formLogin(form -> form
                .loginPage("/login")
                .defaultSuccessUrl("/dashboard")
                .permitAll()
            )
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
                .permitAll()
            )
            .csrf(csrf -> csrf
                .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
                .maximumSessions(1)
            );
        
        return http.build();
    }
    
    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }
}
```

---

## Phase 6: Testing Strategy (Ongoing)

### 6.1 Unit Testing

```java
@ExtendWith(MockitoExtension.class)
class EmployeeServiceTest {
    
    @Mock
    private EmployeeRepository employeeRepository;
    
    @Mock
    private EmployeeMapper employeeMapper;
    
    @InjectMocks
    private EmployeeService employeeService;
    
    @Test
    void testFindById_Success() {
        // Given
        Long employeeId = 1L;
        Employee employee = new Employee();
        employee.setId(employeeId);
        EmployeeDTO expectedDTO = new EmployeeDTO();
        
        when(employeeRepository.findById(employeeId))
            .thenReturn(Optional.of(employee));
        when(employeeMapper.toDTO(employee)).thenReturn(expectedDTO);
        
        // When
        EmployeeDTO result = employeeService.findById(employeeId);
        
        // Then
        assertNotNull(result);
        verify(employeeRepository).findById(employeeId);
        verify(employeeMapper).toDTO(employee);
    }
    
    @Test
    void testFindById_NotFound() {
        // Given
        Long employeeId = 999L;
        when(employeeRepository.findById(employeeId))
            .thenReturn(Optional.empty());
        
        // When/Then
        assertThrows(ResourceNotFoundException.class, 
            () -> employeeService.findById(employeeId));
    }
}
```

### 6.2 Integration Testing

```java
@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class EmployeeControllerIntegrationTest {
    
    @Container
    static PostgreSQLContainer<?> postgres = new PostgreSQLContainer<>("postgres:15-alpine")
        .withDatabaseName("testdb")
        .withUsername("test")
        .withPassword("test");
    
    @Autowired
    private MockMvc mockMvc;
    
    @Autowired
    private ObjectMapper objectMapper;
    
    @Autowired
    private EmployeeRepository employeeRepository;
    
    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
    
    @BeforeEach
    void setUp() {
        employeeRepository.deleteAll();
    }
    
    @Test
    void testCreateEmployee() throws Exception {
        EmployeeDTO employeeDTO = EmployeeDTO.builder()
            .firstName("John")
            .lastName("Doe")
            .salary(new BigDecimal("50000"))
            .build();
        
        mockMvc.perform(post("/api/employees")
                .contentType(MediaType.APPLICATION_JSON)
                .content(objectMapper.writeValueAsString(employeeDTO)))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.id").exists())
            .andExpect(jsonPath("$.firstName").value("John"))
            .andExpect(jsonPath("$.lastName").value("Doe"));
    }
}
```

### 6.3 Performance Testing

```java
@SpringBootTest
@AutoConfigureMockMvc
class PerformanceTest {
    
    @Autowired
    private MockMvc mockMvc;
    
    @Test
    void testConcurrentRequests() throws Exception {
        int numberOfThreads = 100;
        ExecutorService executor = Executors.newFixedThreadPool(numberOfThreads);
        CountDownLatch latch = new CountDownLatch(numberOfThreads);
        
        long startTime = System.currentTimeMillis();
        
        for (int i = 0; i < numberOfThreads; i++) {
            executor.submit(() -> {
                try {
                    mockMvc.perform(get("/api/employees/1"))
                        .andExpect(status().isOk());
                } catch (Exception e) {
                    e.printStackTrace();
                } finally {
                    latch.countDown();
                }
            });
        }
        
        latch.await();
        long endTime = System.currentTimeMillis();
        
        System.out.println("Total time: " + (endTime - startTime) + "ms");
        executor.shutdown();
    }
}
```

---

## Phase 7: Deployment Strategy

### 7.1 Deployment Options

#### Option 1: Traditional Server Deployment
```bash
# Build JAR
mvn clean package -DskipTests

# Run with profile
java -jar -Dspring.profiles.active=prod target/app.jar
```

#### Option 2: Docker Deployment
```dockerfile
# Dockerfile
FROM eclipse-temurin:17-jre-alpine
WORKDIR /app
COPY target/*.jar app.jar
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "app.jar"]
```

```yaml
# docker-compose.yml
version: '3.8'
services:
  app:
    build: .
    ports:
      - "8080:8080"
    environment:
      SPRING_PROFILES_ACTIVE: prod
      SPRING_DATASOURCE_URL: jdbc:postgresql://postgres:5432/appdb
    depends_on:
      - postgres
  
  postgres:
    image: postgres:15-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: ${DB_PASSWORD}
    volumes:
      - postgres_data:/var/lib/postgresql/data

volumes:
  postgres_data:
```

#### Option 3: Kubernetes Deployment
```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: spring-boot-app
spec:
  replicas: 3
  selector:
    matchLabels:
      app: spring-boot-app
  template:
    metadata:
      labels:
        app: spring-boot-app
    spec:
      containers:
      - name: app
        image: your-registry/spring-boot-app:latest
        ports:
        - containerPort: 8080
        env:
        - name: SPRING_PROFILES_ACTIVE
          value: "prod"
        - name: SPRING_DATASOURCE_URL
          valueFrom:
            secretKeyRef:
              name: db-secret
              key: url
---
apiVersion: v1
kind: Service
metadata:
  name: spring-boot-app-service
spec:
  selector:
    app: spring-boot-app
  ports:
  - protocol: TCP
    port: 80
    targetPort: 8080
  type: LoadBalancer
```

### 7.2 Migration Strategies

#### Strategy 1: Big Bang (High Risk)
- Complete migration at once
- Requires extensive testing
- Short downtime window
- All-or-nothing approach

#### Strategy 2: Strangler Fig Pattern (Recommended)
- Gradual migration module by module
- Both systems run in parallel
- Use reverse proxy to route traffic
- Lower risk, longer timeline

```nginx
# nginx.conf - Route traffic based on URL patterns
upstream legacy_app {
    server legacy-server:8080;
}

upstream new_app {
    server new-server:8080;
}

server {
    listen 80;
    
    # New endpoints go to Spring Boot
    location /api/ {
        proxy_pass http://new_app;
    }
    
    # Legacy endpoints stay on Struts
    location / {
        proxy_pass http://legacy_app;
    }
}
```

#### Strategy 3: Blue-Green Deployment
- Two identical production environments
- Switch traffic after validation
- Easy rollback
- Requires double infrastructure

---

## Timeline & Resource Estimation

### Estimated Timeline: 4-6 months

| Phase | Duration | Team Size | Key Roles |
|-------|----------|-----------|-----------|
| Assessment & Planning | 2-3 weeks | 3-4 | Architect, BA, DBA |
| Infrastructure Setup | 1-2 weeks | 2-3 | DevOps, Backend Dev |
| Database Migration | 3-4 weeks | 2-3 | DBA, Backend Dev |
| Backend Migration | 6-8 weeks | 4-5 | Backend Devs, Architect |
| Frontend Migration | 4-6 weeks | 3-4 | Frontend Devs, UX |
| Testing | Ongoing | 2-3 | QA Engineers |
| Deployment | 1-2 weeks | 3-4 | DevOps, All Devs |

### Team Composition
- **Solution Architect**: 1
- **Backend Developers**: 3-4
- **Frontend Developers**: 2-3
- **Database Administrator**: 1-2
- **DevOps Engineer**: 1-2
- **QA Engineers**: 2-3
- **Business Analyst**: 1

---

## Risk Mitigation

### Technical Risks
1. **Data Loss During Migration**
   - Mitigation: Comprehensive backup strategy, dry runs, validation scripts

2. **Performance Degradation**
   - Mitigation: Load testing, performance profiling, optimization

3. **Integration Issues**
   - Mitigation: API contracts, integration tests, mock services

4. **Security Vulnerabilities**
   - Mitigation: Security audits, penetration testing, OWASP compliance

### Business Risks
1. **Extended Downtime**
   - Mitigation: Strangler pattern, parallel run, rollback plan

2. **User Resistance**
   - Mitigation: Training, documentation, gradual rollout

3. **Budget Overrun**
   - Mitigation: Phased approach, regular reviews, contingency buffer

---

## Success Criteria

### Technical Metrics
- [ ] All functionality migrated and tested
- [ ] Performance meets or exceeds legacy system
- [ ] Zero data loss during migration
- [ ] 99.9% uptime SLA
- [ ] API response time < 200ms (95th percentile)
- [ ] Code coverage > 80%

### Business Metrics
- [ ] User acceptance > 90%
- [ ] Training completion rate > 95%
- [ ] Support tickets < baseline
- [ ] Business process continuity maintained

---

## Post-Migration Activities

### Immediate (Week 1-2)
- Monitor system performance
- Address critical bugs
- User support and training
- Documentation updates

### Short-term (Month 1-3)
- Performance optimization
- Feature enhancements
- Technical debt reduction
- Knowledge transfer

### Long-term (Month 3+)
- Decommission legacy system
- Archive legacy data
- Continuous improvement
- New feature development

---

## Appendix

### A. Configuration Examples

#### application.yml
```yaml
spring:
  application:
    name: modernized-app
  
  datasource:
    url: jdbc:postgresql://localhost:5432/appdb
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
    hikari:
      maximum-pool-size: 10
      minimum-idle: 5
  
  jpa:
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        dialect: org.hibernate.dialect.PostgreSQLDialect
        format_sql: true
    show-sql: false
  
  flyway:
    enabled: true
    locations: classpath:db/migration
  
  security:
    oauth2:
      client:
        registration:
          google:
            client-id: ${GOOGLE_CLIENT_ID}
            client-secret: ${GOOGLE_CLIENT_SECRET}

logging:
  level:
    root: INFO
    com.company.app: DEBUG
  pattern:
    console: "%d{yyyy-MM-dd HH:mm:ss} - %msg%n"

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  metrics:
    export:
      prometheus:
        enabled: true
```

### B. Useful Resources

#### Documentation
- [Spring Boot Documentation](https://spring.io/projects/spring-boot)
- [Spring Data JPA](https://spring.io/projects/spring-data-jpa)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Flyway Documentation](https://flywaydb.org/documentation/)

#### Tools
- [Spring Initializr](https://start.spring.io/)
- [DB2 to PostgreSQL Migration Tools](https://www.postgresql.org/docs/current/migration.html)
- [JUnit 5](https://junit.org/junit5/)
- [Testcontainers](https://www.testcontainers.org/)

#### Best Practices
- [12-Factor App](https://12factor.net/)
- [REST API Design](https://restfulapi.net/)
- [Clean Code Principles](https://www.amazon.com/Clean-Code-Handbook-Software-Craftsmanship/dp/0132350882)

---

## Conclusion

This modernization plan provides a comprehensive roadmap for migrating from a legacy Struts/JSP/DB2 application to a modern Spring Boot/PostgreSQL stack. The key to success is:

1. **Thorough Planning**: Understand the current system completely
2. **Incremental Approach**: Migrate in phases, not all at once
3. **Comprehensive Testing**: Test at every stage
4. **Risk Mitigation**: Have rollback plans ready
5. **Team Collaboration**: Involve all stakeholders
6. **Documentation**: Keep everything well-documented

The estimated timeline is 4-6 months with a team of 8-12 people, but this can vary based on application complexity and team experience.

**Next Steps:**
1. Review and approve this plan
2. Assemble the migration team
3. Begin Phase 1: Assessment & Planning
4. Set up project tracking and communication channels
5. Schedule regular review meetings

Good luck with your modernization journey!